"""已发布单元的预览、冲突决策和原子导入。"""

import hashlib
import json
import unicodedata

from fastapi import APIRouter, HTTPException, Request

from analytics import now
from database import Database
from phrase_focus import entry_type_of
from question_scope import current_student_id
from textbooks import catalog_guard, published_book
from words import check_import_item, prepare_import_item, word_insert_statements

router = APIRouter()
STATUSES = ('new', 'reuse', 'conflict', 'joined', 'deleted', 'invalid')


def digest(payload):
    """为幂等键或预览快照生成稳定摘要。"""
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def match_text(text):
    """只折叠空白，保留拼写、大小写及标点。"""
    return ' '.join(text.split())


def potential_collision(english):
    """发现大小写和标点差异，供家长判断。"""
    return ''.join(char for char in match_text(english).casefold()
                   if not unicodedata.category(char).startswith('P'))


async def library_revision(db, student_id):
    """读取会影响复用结果的个人本修订号。"""
    row = await db.first('SELECT revision FROM word_library_revision WHERE student_id=? AND deleted=0', (student_id,))
    return row['revision'] if row else 0


async def preview(db, student_id, payload):
    """重新读取册次版本、词条来源和当前个人本，再构造行级预览。"""
    if not isinstance(payload, dict) or type(payload.get('book_id')) is not int:
        raise HTTPException(422, '请选择教材')
    units = payload.get('unit_ids')
    if (not isinstance(units, list) or not 1 <= len(units) <= 100 or
            any(type(unit) is not int for unit in units) or len(set(units)) != len(units)):
        raise HTTPException(422, '请选择有效单元')
    book = await published_book(db, payload['book_id'])
    if book['revision'] != payload.get('revision'):
        raise HTTPException(409, '教材已更新，请重新选择单元')
    packed_units = json.dumps(sorted(units))
    valid = await db.first('''SELECT COUNT(*) AS n FROM textbook_unit WHERE deleted=0 AND verified=1
        AND book_id=? AND id IN (SELECT value FROM json_each(?))''', (book['id'], packed_units))
    if valid['n'] != len(units):
        raise HTTPException(404, '部分单元不可导入')
    revision = await library_revision(db, student_id)
    entries = await db.all('''SELECT e.id,e.content,e.unit_id,s.word_id source_word_id,w.deleted word_deleted
        FROM textbook_entry e JOIN textbook_unit u ON u.id=e.unit_id
        LEFT JOIN student_word_source s ON s.entry_id=e.id AND s.student_id=? AND s.deleted=0
        LEFT JOIN word w ON w.id=s.word_id AND w.student_id=s.student_id
        WHERE e.book_id=? AND e.deleted=0 AND e.unit_id IN (SELECT value FROM json_each(?))
        ORDER BY u.position,e.position,e.id LIMIT 1001''', (student_id, book['id'], packed_units))
    if len(entries) > 1000:
        raise HTTPException(422, '每批最多 1000 条，请分次选择单元')
    existing = await db.all('SELECT id,english,chinese,entry_type FROM word WHERE student_id=? AND deleted=0',
                            (student_id,))
    by_english = {}
    for word in existing:
        by_english.setdefault(potential_collision(word['english']), []).append(word)
    signatures = {}
    for entry in entries:
        content = json.loads(entry['content'])
        english, chinese = content.get('english'), content.get('chinese')
        if isinstance(english, str) and isinstance(chinese, str):
            signatures.setdefault(potential_collision(english), set()).add(
                (match_text(english), match_text(chinese), content.get('entry_type') or entry_type_of(english)))
    rows, records = [], {}
    for entry in entries:
        entry_id = entry['id']
        content = json.loads(entry['content'])
        data, tags, ok = check_import_item(content, book, set())
        word_id = entry['source_word_id']
        row = {'entry_id': entry_id, 'unit_id': entry['unit_id'], **data, 'word_id': word_id,
               'candidates': [], 'status': 'invalid'}
        rows.append(row)
        if not ok:
            continue
        record, result = prepare_import_item(content, data, tags, len(rows) - 1)
        records[entry_id] = record
        row['entry_type'] = record['entry_type']
        if 'focus_error' in result:
            row['focus_error'] = result['focus_error']
        if word_id is not None:
            row['status'] = 'joined' if entry['word_deleted'] == 0 else 'deleted'
            continue
        english = match_text(data['english'])
        chinese = match_text(data['chinese'])
        collision = potential_collision(english)
        candidates = by_english.get(collision, [])
        row['candidates'] = candidates
        if not candidates:
            row['status'] = 'conflict' if len(signatures[collision]) > 1 else 'new'
        elif len(candidates) == 1 and match_text(candidates[0]['english']) == english and (
                match_text(candidates[0]['chinese']), candidates[0]['entry_type']) == (chinese, record['entry_type']):
            row.update(status='reuse', word_id=candidates[0]['id'])
        else:
            row['status'] = 'conflict'
    if await library_revision(db, student_id) != revision:
        raise HTTPException(409, '单词本已更新，请重新预览')
    head = await published_book(db, book['id'])
    if head['revision'] != book['revision']:
        raise HTTPException(409, '教材已更新，请重新选择单元')
    token = digest([student_id, book['id'], book['revision'], revision, sorted(units)])
    return book, revision, records, {'token': token, 'rows': rows, 'counts': {
        status: sum(row['status'] == status for row in rows) for status in STATUSES}}


@router.post('/api/words/textbook/preview')
async def preview_words(request: Request):
    """预览单元的新增、复用和冲突。"""
    db = Database(request.scope['env'].DB)
    _, _, _, result = await preview(db, current_student_id(request), await request.json())
    return result


async def replay(db, student_id, key, signature):
    """同学生、同请求键和相同内容时返回第一次结果。"""
    row = await db.first('SELECT digest,result FROM textbook_import WHERE student_id=? AND request_key=? AND deleted=0',
                         (student_id, key))
    if row:
        if row['digest'] != signature:
            raise HTTPException(409, '此请求编号已用于其他内容')
        return json.loads(row['result'])
    return None


def store_result(student_id, key, signature, result):
    """把新词与幂等回执放进同一个写事务。"""
    return ('INSERT INTO textbook_import(student_id,request_key,digest,result) VALUES(?,?,?,?)',
            (student_id, key, signature, json.dumps(result, ensure_ascii=False)))


async def allocate_words(db, student_id, records):
    """组装写入新词的事务语句，按 D1 单个绑定长度分段。"""
    if not records:
        return []
    # scope-ok: 词编号全站唯一，检查全表最大值
    maximum = (await db.first('SELECT COALESCE(MAX(id),0) AS id FROM word'))['id']
    statements = [
        # scope-ok: 词编号全站唯一，冲突回滚整个事务
        ('UPDATE write_guard SET revision=CASE WHEN (SELECT COALESCE(MAX(id),0) FROM word)=? THEN revision+1 ELSE NULL END WHERE id=1',
         (maximum,))]
    stamp = now().isoformat(' ')
    for index, record in enumerate(records, maximum + 1):
        record['id'] = index
        if record['focus_status'] == 'confirmed':
            record['focus_updated_at'] = stamp
    statements += word_insert_statements(records, student_id, stamp)
    return statements


async def confirm(db, student_id, payload):
    """按明确的行级决策确认，版本、关联、计数与新词一起提交。"""
    key = payload.get('request_key') if isinstance(payload, dict) else None
    if not isinstance(key, str) or not 16 <= len(key) <= 80:
        raise HTTPException(422, '确认请求编号无效')
    key = 'book:' + key
    signature = digest(payload)
    previous = await replay(db, student_id, key, signature)
    if previous is not None:
        return previous
    book, revision, records, result = await preview(db, student_id, payload)
    if result['token'] != payload.get('token'):
        raise HTTPException(409, '预览已更新，请重新检查')
    choices = payload.get('choices')
    if not isinstance(choices, dict):
        raise HTTPException(422, '请确认需要处理的词条')
    known = {str(row['entry_id']) for row in result['rows']}
    if set(choices) - known:
        raise HTTPException(422, '存在未预览的词条')
    new_words, actions = {}, []
    for row in result['rows']:
        entry_id, status = row['entry_id'], row['status']
        decision = choices.get(str(entry_id))
        if decision is None or decision == 'skip':
            continue
        if status == 'joined' and decision == 'joined':
            actions.append((row, row['word_id'], 'joined'))
        elif status == 'reuse' and decision == 'reuse':
            actions.append((row, row['word_id'], 'reused'))
        elif status == 'conflict' and type(decision) is int and decision in {w['id'] for w in row['candidates']}:
            actions.append((row, decision, 'reused'))
        elif status in ('new', 'deleted', 'conflict') and decision == 'new':
            record = records[entry_id]
            # 本批可共享拼写、释义和类型完全相同的新建词条。
            group = (match_text(record['english']), match_text(record['chinese']), record['entry_type'])
            first = group not in new_words
            actions.append((row, new_words.setdefault(group, record), 'new' if first else 'reused'))
        else:
            raise HTTPException(422, '请先处理存在冲突的词条')
    for attempt in range(2):
        statements = [catalog_guard(book), ('''UPDATE write_guard SET revision=CASE WHEN COALESCE(
            (SELECT revision FROM word_library_revision WHERE student_id=? AND deleted=0),0)=?
            THEN revision+1 ELSE NULL END WHERE id=1''', (student_id, revision))]
        statements += await allocate_words(db, student_id, list(new_words.values()))
        source_ids, links, output = [], [], []
        for row, word, status in actions:
            word_id = word['id'] if isinstance(word, dict) else word
            output.append({'entry_id': row['entry_id'], 'word_id': word_id, 'status': status})
            if status != 'joined':
                links.append([row['entry_id'], word_id])
            if row['status'] == 'deleted':
                source_ids.append(row['entry_id'])
        if source_ids:
            statements.append(('''UPDATE student_word_source SET deleted=1 WHERE student_id=? AND deleted=0
                AND entry_id IN (SELECT value FROM json_each(?))''', (student_id, json.dumps(source_ids))))
        if links:
            statements.append(('''INSERT INTO student_word_source(student_id,entry_id,word_id,revision)
                SELECT ?,value->>0,value->>1,? FROM json_each(?)''', (student_id, book['revision'], json.dumps(links))))
        response = {'rows': output, 'word_ids': list(dict.fromkeys(row['word_id'] for row in output)),
                    'counts': {status: sum(row['status'] == status for row in output)
                               for status in ('new', 'reused', 'joined')}}
        statements.append(store_result(student_id, key, signature, response))
        try:
            await db.batch(statements)
            return response
        except Exception:
            previous = await replay(db, student_id, key, signature)
            if previous is not None:
                return previous
            if attempt or await library_revision(db, student_id) != revision:
                raise HTTPException(409, '教材或单词本已更新，请重新预览')
    raise HTTPException(409, '请重新预览')


@router.post('/api/words/textbook/confirm')
async def confirm_words(request: Request):
    """确认单元导入，并返回本次实际可练习的个人词编号。"""
    return await confirm(Database(request.scope['env'].DB), current_student_id(request), await request.json())
