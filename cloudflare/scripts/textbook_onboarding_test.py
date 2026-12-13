"""用自编词条验证教材、册次修订、学生隔离和照片转词表。"""

import asyncio
import secrets
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import accounts_test
from accounts_test import ROOT, run
from starmap_test import adapter, check
from fastapi import HTTPException
import auth
import onboarding
import review
import textbook_import
import textbooks
import word_scan
import words

MIGRATION = ROOT / 'migrations' / '0019_textbook_onboarding.sql'


def setup_db():
    """沿用生产迁移，建立两个家庭及同家庭第二个学生。"""
    connection = accounts_test.build_db()
    connection.executescript(MIGRATION.read_text(encoding='utf-8'))
    connection.executescript("""
        INSERT INTO app_user(id,name,created_at) VALUES(2,'家庭乙',CURRENT_TIMESTAMP);
        INSERT INTO student(id,user_id,name,created_at,updated_at) VALUES
            (2,1,'学生二',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP),
            (3,2,'学生三',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP);
    """)
    return connection, adapter(connection)


def request(data, student=1, admin=True, method='PUT'):
    """构造带可信身份与模拟 JSON 的请求。"""
    return SimpleNamespace(scope={'easyfix': {'student_id': student, 'is_admin': admin},
                                  'env': SimpleNamespace(DB=None, MIGRATION_READY='true')},
                           method=method, json=AsyncMock(return_value=data), query_params={}, headers={},
                           url=SimpleNamespace(path='/api/words/batch'))


def expect_status(status, action):
    """确认预期的 API 错误码。"""
    try:
        run(action)
    except HTTPException as error:
        assert error.status_code == status, error.detail
    else:
        raise AssertionError(f'应返回 HTTP {status}')


def manifest(subject, status='published', revision=0):
    """两单元的原创词条只用于本地测试。"""
    metadata = dict.fromkeys(textbooks.METADATA_KEYS, '测试')
    metadata['sharing_allowed'] = True
    return {'code': 'local-sample', 'subject_id': subject, 'grade': 6, 'semester': 1, 'status': status,
            'revision': revision, 'metadata': metadata, 'units': [
                {'code': 'u1', 'title': 'Unit 1', 'verified': True, 'evidence': '自编页 1',
                 'entries': [{'code': 'reed-1', 'english': 'reed', 'chinese': '芦苇'},
                             {'code': 'bank', 'english': 'bank', 'chinese': '河岸'}]},
                {'code': 'u2', 'title': 'Unit 2', 'verified': True, 'evidence': '自编页 2',
                 'entries': [{'code': 'reed-2', 'english': 'reed', 'chinese': '芦苇'},
                             {'code': 'phrase', 'english': 'build a raft', 'chinese': '造木筏',
                              'focus_spec': {'tokens': []}}]},
                {'code': 'u3', 'title': 'Unit 3', 'entries': []},
            ]}


def publish(db, status='published', revision=0):
    """通过实际的管理员入口校验与保存清单。"""
    subject = run(db.first("SELECT id FROM subject WHERE name='英语'"))['id']
    data = manifest(subject, status, revision)
    with patch.object(textbooks, 'Database', return_value=db):
        report = run(textbooks.maintain_book(request(data, method='POST')))
        assert report == {'units': 3, 'entries': 4, 'verified_units': 2, 'revision': revision}
        run(textbooks.maintain_book(request(data)))
    return subject


def get_selection(db):
    """取当前已发布册次的两个审核单元。"""
    book = run(db.first('SELECT id,revision FROM textbook_book WHERE deleted=0'))
    units = run(db.all('SELECT id FROM textbook_unit WHERE verified=1 AND deleted=0 ORDER BY position'))
    return {'book_id': book['id'], 'revision': book['revision'], 'unit_ids': [unit['id'] for unit in units]}


def check_preview(db, student, selection):
    """取得对口的预览快照。"""
    return run(textbook_import.preview(db, student, selection))[3]


def confirmation(selection, preview, key=None, **overrides):
    """将安全默认项设置为确认，冲突项按用例显式指定。"""
    choices = {}
    for row in preview['rows']:
        decision = overrides.get(row['english'], row['status'])
        if decision not in ('conflict', 'invalid', 'deleted'):
            choices[str(row['entry_id'])] = decision
    return {**selection, 'token': preview['token'], 'choices': choices,
            'request_key': key or secrets.token_hex(16)}


def test_preview_select_confirm_replay_and_isolate():
    """只导入勾选单元，复用唯一精确项，冲突显式另存，其他学生独立。"""
    c, db = setup_db()
    subject = publish(db)
    old = run(words.import_words(db, {'words': [{'english': 'reed', 'chinese': '芦苇'},
                                                {'english': 'bank', 'chinese': '银行'}]}, 1))
    c.execute('UPDATE word SET correct_count=5 WHERE id=?', (old['results'][0]['id'],))
    selection = get_selection(db)
    first_unit = {**selection, 'unit_ids': selection['unit_ids'][:1]}
    p = check_preview(db, 1, first_unit)
    assert p['counts']['reuse'] == p['counts']['conflict'] == 1
    payload = confirmation(first_unit, p, bank='new')
    result = run(textbook_import.confirm(db, 1, payload))
    assert result['counts'] == {'new': 1, 'reused': 1, 'joined': 0}
    assert run(textbook_import.confirm(db, 1, payload)) == result
    expect_status(409, textbook_import.confirm(db, 1, {**payload, 'choices': {}}))
    expect_status(409, textbook_import.confirm(db, 2, payload))
    assert c.execute('SELECT correct_count FROM word WHERE id=?', (old['results'][0]['id'],)).fetchone()[0] == 5
    with patch.object(textbooks, 'Database', return_value=db):
        got = run(textbooks.list_units(selection['book_id'], request({}, student=1)))
        assert [unit['joined_count'] for unit in got['units']] == [2, 0, 0]
        run(textbooks.choose_book(subject, request({'book_id': selection['book_id'],
                                                    'unit_id': selection['unit_ids'][0]})))
        assert run(textbooks.current_book(subject, request({}, student=3))) is None
        assert all(not unit['joined_count'] for unit in run(textbooks.list_units(
            selection['book_id'], request({}, student=2)))['units'])
    assert check_preview(db, 2, selection)['counts']['new'] == 4
    assert check_preview(db, 3, selection)['counts']['new'] == 4


def test_concurrent_confirm_and_deleted_reimport():
    """同一请求并发写一次。重复单元共用一词，软删除后要求明确重建。"""
    c, db = setup_db()
    publish(db)
    selection = get_selection(db)
    p = check_preview(db, 1, selection)
    assert any('focus_error' in row for row in p['rows'])
    payload = confirmation(selection, p)

    async def both():
        """同时提交同一快照。"""
        return await asyncio.gather(textbook_import.confirm(db, 1, payload), textbook_import.confirm(db, 1, payload))

    results = run(both())
    assert results[0] == results[1]
    assert results[0]['counts'] == {'new': 3, 'reused': 1, 'joined': 0}
    reed_ids = c.execute("SELECT id FROM word WHERE english='reed' AND student_id=1").fetchall()
    assert len(reed_ids) == 1
    old_id = reed_ids[0][0]
    c.execute('UPDATE word SET deleted=1 WHERE id=?', (old_id,))
    p = check_preview(db, 1, selection)
    assert p['counts']['deleted'] == 2
    remade = run(textbook_import.confirm(db, 1, confirmation(selection, p, reed='new')))
    assert old_id not in remade['word_ids'] and remade['counts']['new'] == 1


def test_withdraw_stale_and_rollback():
    """撤下后拒绝旧预览，数据库失败时保留旧书和现有个人本。"""
    c, db = setup_db()
    publish(db)
    selection = get_selection(db)
    p = check_preview(db, 1, selection)
    payload = confirmation(selection, p)
    c.executescript("""CREATE TRIGGER fail_source BEFORE INSERT ON student_word_source
        BEGIN SELECT RAISE(ABORT,'simulated write failure'); END;""")
    expect_status(409, textbook_import.confirm(db, 1, payload))
    assert c.execute('SELECT COUNT(*) FROM word').fetchone()[0] == 0
    c.execute('DROP TRIGGER fail_source')
    run(textbook_import.confirm(db, 1, payload))
    stale = confirmation(selection, check_preview(db, 1, selection))
    publish(db, 'withdrawn', 1)
    expect_status(404, textbook_import.confirm(db, 1, stale))
    assert c.execute('SELECT COUNT(*) FROM word WHERE deleted=0').fetchone()[0] == 3
    with patch.object(textbooks, 'Database', return_value=db):
        expect_status(403, textbooks.maintain_book(request({}, admin=False, method='POST')))


def test_student_context_and_real_dictation():
    """旧页面写入先被 409 拦截，单词、词组各一条也能完成一次默写。"""
    c, db = setup_db()
    req = request({}, method='POST')
    req.headers['x-easyfix-expected-student'] = '1'
    upstream = AsyncMock()
    with patch.object(auth, 'resolve_identity', AsyncMock(return_value=({'student_id': 2, 'is_admin': False}, False))):
        response = run(auth.guard(req, upstream))
    assert response.status_code == 409
    upstream.assert_not_awaited()
    assert run(onboarding.onboarding_progress(db, 1))['show']
    for student, item in ((1, {'english': 'kite', 'chinese': '风筝'}),
                          (2, {'english': 'take a walk', 'chinese': '散步'})):
        imported = run(words.import_words(db, {'words': [item]}, student))
        word_id = imported['results'][0]['id']
        assert run(onboarding.onboarding_progress(db, student))['show']
        session = run(review.start_session(db, student, 10, None, str(word_id), None, None))
        assert session['total'] == 1
        run(review.submit_session(db, student, {'session_id': session['session_id'], 'duration': 1,
            'results': [{'word_id': word_id, 'review_type': 1, 'is_correct': False}]}))
        progress = run(onboarding.onboarding_progress(db, student))
        assert progress['completed'] and not progress['show']
    assert run(onboarding.onboarding_progress(db, 3))['show']


def test_photo_recognition_retry_and_confirm():
    """读图失败可重试，两栏模拟结果保留缺字，确认前个人本为空。"""
    c, db = setup_db()
    c.execute("INSERT INTO runtime_config(name,value,updated_at) VALUES('word_photo_import','true',CURRENT_TIMESTAMP)")
    c.execute("INSERT INTO word_scan(id,student_id,image_digest,status,expires_at) VALUES('demo',1,'hash','pending',9999999999)")
    c.commit()
    parsed = word_scan.clean_rows({'rows': [
        {'english': 'oar', 'chinese': '桨', 'phonetic': '/ɔː/'},
        {'english': 'set sail', 'note': '跨页，中文不清', 'entry_type': 'phrase'},
    ]})
    assert parsed[0]['phonetic'] == '/ɔː/' and not parsed[1]['chinese']
    worker = AsyncMock(side_effect=[TimeoutError(), parsed])
    with patch.object(word_scan, 'Database', return_value=db), patch.object(word_scan, 'recognize_photo', worker):
        expect_status(404, word_scan.get_scan('demo', request({}, student=2)))
        assert run(word_scan.advance_scan('demo', request({})))['status'] == 'failed'
        assert run(word_scan.advance_scan('demo', request({})))['status'] == 'ready'
        assert run(word_scan.advance_scan('demo', request({})))['status'] == 'ready'
        assert worker.await_count == 2
        assert c.execute('SELECT COUNT(*) FROM word').fetchone()[0] == 0
        expect_status(422, word_scan.confirm_scan('demo', request({'words': parsed})))
        payload = {'words': parsed[:1]}
        result = run(word_scan.confirm_scan('demo', request(payload)))
        assert result['count'] == 1
        assert run(word_scan.confirm_scan('demo', request(payload))) == result
        expect_status(404, word_scan.confirm_scan('demo', request(payload, student=3)))


if __name__ == '__main__':
    checks = [value for key, value in list(globals().items()) if key.startswith('test_')]
    sys_exit = sum(not check(test.__name__, test) for test in checks)
    raise SystemExit(sys_exit)
