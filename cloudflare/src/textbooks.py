"""公共英语教材目录、管理员清单维护和学生选书。"""

import json
import re

from fastapi import APIRouter, HTTPException, Request

from database import Database
from identity import require_admin
from question_scope import current_student_id
from words import check_import_item

router = APIRouter()

METADATA_KEYS = ('title', 'publisher', 'series', 'system', 'starting_grade', 'edition', 'volume',
                 'source', 'license', 'acquired_on', 'reviewer')
STATES = ('draft', 'published', 'withdrawn')


def book_view(row):
    """展开书目并省去仅供管理员查看的来源审核字段。"""
    metadata = json.loads(row['metadata'])
    return {**{key: (metadata.get(key) or '') for key in METADATA_KEYS[:7]},
            **{key: row[key] for key in ('id', 'code', 'subject_id', 'grade', 'semester', 'revision')}}


async def published_book(db, book_id):
    """只查仍在使用的公开册次。"""
    row = await db.first("SELECT * FROM textbook_book WHERE id=? AND deleted=0 AND status='published'", (book_id,))
    if not row:
        raise HTTPException(404, '教材不可用')
    return row


@router.get('/api/textbooks')
async def list_books(request: Request, subject_id: int, grade: int, semester: int):
    """按学习阶段列出公开教材与收录范围。"""
    db = Database(request.scope['env'].DB)
    rows = await db.all(
        """SELECT b.*,
           (SELECT title FROM textbook_unit u WHERE u.book_id=b.id AND u.deleted=0 ORDER BY position,id LIMIT 1) first_unit,
           (SELECT COUNT(*) FROM textbook_unit u WHERE u.book_id=b.id AND u.deleted=0) total_units,
           (SELECT COUNT(*) FROM textbook_unit u WHERE u.book_id=b.id AND u.deleted=0 AND u.verified=1) available_units
           FROM textbook_book b WHERE b.subject_id=? AND b.grade=? AND b.semester=?
             AND b.status='published' AND b.deleted=0 ORDER BY b.code""", (subject_id, grade, semester))
    return [{**book_view(row), **{key: row[key] for key in ('first_unit', 'total_units', 'available_units')}} for row in rows]


@router.get('/api/textbooks/{book_id}/units')
async def list_units(book_id: int, request: Request):
    """列出单元与当前学生有效来源数。"""
    db = Database(request.scope['env'].DB)
    book = await published_book(db, book_id)
    rows = await db.all(
        """SELECT u.id,u.title,u.position,u.verified,COUNT(e.id) entry_count,COUNT(w.id) joined_count
           FROM textbook_unit u LEFT JOIN textbook_entry e ON e.unit_id=u.id AND e.deleted=0 AND u.verified=1
           LEFT JOIN student_word_source s ON s.entry_id=e.id AND s.student_id=? AND s.deleted=0
           LEFT JOIN word w ON w.id=s.word_id AND w.student_id=s.student_id AND w.deleted=0
           WHERE u.book_id=? AND u.deleted=0 GROUP BY u.id ORDER BY u.position,u.id""",
        (current_student_id(request), book_id))
    return {'book': book_view(book), 'units': rows}


@router.get('/api/me/textbooks/{subject_id}')
async def current_book(subject_id: int, request: Request):
    """返回当前学生的选书偏好。"""
    return await Database(request.scope['env'].DB).first(
        """SELECT s.book_id,s.unit_id,s.revision,b.grade,b.semester,
           (b.status='published' AND b.deleted=0) available
           FROM student_book s JOIN textbook_book b ON b.id=s.book_id
           WHERE s.student_id=? AND s.subject_id=? AND s.deleted=0""",
        (current_student_id(request), subject_id))


@router.put('/api/me/textbooks/{subject_id}')
async def choose_book(subject_id: int, request: Request):
    """保存选书并保留历史，支持清除当前偏好。"""
    db = Database(request.scope['env'].DB)
    student_id = current_student_id(request)
    payload = await request.json()
    if not isinstance(payload, dict):
        raise HTTPException(422, '选书请求无效')
    book_id, unit_id = payload.get('book_id'), payload.get('unit_id')
    statements = [('UPDATE student_book SET deleted=1 WHERE student_id=? AND subject_id=? AND deleted=0',
                   (student_id, subject_id))]
    if book_id is not None:
        if type(book_id) is not int or (unit_id is not None and type(unit_id) is not int):
            raise HTTPException(422, '教材或单元编号无效')
        book = await published_book(db, book_id)
        if book['subject_id'] != subject_id:
            raise HTTPException(404, '教材不属于该学科')
        if unit_id is not None and not await db.first(
            'SELECT id FROM textbook_unit WHERE id=? AND book_id=? AND deleted=0', (unit_id, book_id)
        ):
            raise HTTPException(404, '单元不属于该教材')
        statements.insert(0, catalog_guard(book))
        statements.append(('INSERT INTO student_book(student_id,subject_id,book_id,unit_id,revision) VALUES(?,?,?,?,?)',
                           (student_id, subject_id, book_id, unit_id, book['revision'])))
    try:
        await db.batch(statements)
    except Exception as error:
        raise HTTPException(409, '教材已更新，请重新选择') from error
    return {'saved': True}


def catalog_guard(book):
    """在写事务内锁定预览所使用的公开版本。"""
    return ("""UPDATE write_guard SET revision=CASE WHEN EXISTS(
        SELECT 1 FROM textbook_book WHERE id=? AND revision=? AND status='published' AND deleted=0
        ) THEN revision+1 ELSE NULL END WHERE id=1""", (book['id'], book['revision']))


def valid_code(value):
    """编码在后续修订中保持稳定。"""
    return isinstance(value, str) and re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,79}', value)


def validate_manifest(manifest):
    """检查清单结构、逐单元审核证据与共享许可声明。"""
    if not isinstance(manifest, dict) or not valid_code(manifest.get('code')):
        raise HTTPException(422, '册次编码无效')
    status = manifest.get('status')
    if status not in STATES:
        raise HTTPException(422, '册次状态无效')
    for key, high in (('subject_id', 2147483647), ('grade', 12), ('semester', 2)):
        if type(manifest.get(key)) is not int or not 1 <= manifest[key] <= high:
            raise HTTPException(422, f'{key} 无效')
    metadata = manifest.get('metadata')
    if not isinstance(metadata, dict) or any(not isinstance(metadata.get(key, ''), str) for key in METADATA_KEYS):
        raise HTTPException(422, '教材信息无效')
    if status == 'published' and (metadata.get('sharing_allowed') is not True or
                                 not all(metadata.get(key, '').strip() for key in METADATA_KEYS)):
        raise HTTPException(422, '发布前需填写版本、来源、审核人和共享授权')
    units = manifest.get('units')
    if not isinstance(units, list) or not 1 <= len(units) <= 100:
        raise HTTPException(422, '每册需包含 1 到 100 个单元')
    unit_codes, entry_codes = set(), set()
    count = 0
    for unit in units:
        if (not isinstance(unit, dict) or not valid_code(unit.get('code')) or unit['code'] in unit_codes
                or not isinstance(unit.get('title'), str) or not unit['title'].strip()
                or not isinstance(unit.get('entries'), list)):
            raise HTTPException(422, '单元编码、标题或条目无效')
        unit_codes.add(unit['code'])
        if unit.get('verified') is True:
            if not unit['entries'] or not isinstance(unit.get('evidence'), str) or not unit['evidence'].strip():
                raise HTTPException(422, '已审核单元需包含条目及页码或其他审核证据')
            count += 1
        for item in unit['entries']:
            if not isinstance(item, dict):
                raise HTTPException(422, '词条无效')
            _, _, valid = check_import_item(item, {}, set())
            if (not valid_code(item.get('code')) or item['code'] in entry_codes or not valid
                    or not isinstance(item.get('phonetic', ''), str)):
                raise HTTPException(422, '词条内容或稳定编码无效')
            entry_codes.add(item['code'])
    if len(entry_codes) > 3000 or (status == 'published' and count == 0):
        raise HTTPException(422, '每册最多 3000 条，发布至少需要一个已审核单元')
    return {'units': len(units), 'entries': len(entry_codes), 'verified_units': count}


@router.post('/api/admin/textbooks/preview')
@router.put('/api/admin/textbooks')
async def maintain_book(request: Request):
    """预检完整清单，或用一次事务发布、修订及下架。"""
    require_admin(request)
    db = Database(request.scope['env'].DB)
    manifest = await request.json()
    summary = validate_manifest(manifest)
    code, status = manifest['code'], manifest['status']
    old = await db.first('SELECT * FROM textbook_book WHERE code=? AND deleted=0', (code,))
    revision = old['revision'] if old else 0
    if old and any(old[key] != manifest[key] for key in ('subject_id', 'grade', 'semester')):
        raise HTTPException(422, '请为不同册次分配新编码')
    if not await db.first("SELECT id FROM subject WHERE id=? AND name='英语' AND deleted=0", (manifest['subject_id'],)):
        raise HTTPException(422, '当前只支持英语教材')
    if request.method == 'POST':
        return {**summary, 'revision': revision}
    if manifest.get('revision') != revision:
        raise HTTPException(409, '请重新预检教材版本')
    units, entries = [], []
    metadata = {key: manifest['metadata'].get(key) for key in (*METADATA_KEYS, 'sharing_allowed')}
    metadata['unit_evidence'] = {}
    for position, unit in enumerate(manifest['units']):
        units.append([unit['code'], unit['title'], position, int(unit.get('verified') is True)])
        metadata['unit_evidence'][unit['code']] = unit.get('evidence', '')
        for index, entry in enumerate(unit['entries']):
            content = {key: entry[key] for key in ('english', 'chinese', 'phonetic', 'entry_type', 'focus_spec') if key in entry}
            entries.append([unit['code'], entry['code'], index, json.dumps(content, ensure_ascii=False)])
    statements = [
        ("""UPDATE write_guard SET revision=CASE WHEN COALESCE(
            (SELECT revision FROM textbook_book WHERE code=? AND deleted=0),0)=?
            THEN revision+1 ELSE NULL END WHERE id=1""", (code, revision)),
        ("""INSERT INTO textbook_book(code,subject_id,grade,semester,metadata,status) VALUES(?,?,?,?,?,?)
            ON CONFLICT(code) DO UPDATE SET metadata=excluded.metadata,status=excluded.status,revision=revision+1""",
         (code, manifest['subject_id'], manifest['grade'], manifest['semester'], json.dumps(metadata, ensure_ascii=False), status)),
        ('UPDATE textbook_unit SET deleted=1 WHERE book_id=(SELECT id FROM textbook_book WHERE code=?) AND deleted=0', (code,)),
        ('UPDATE textbook_entry SET deleted=1 WHERE book_id=(SELECT id FROM textbook_book WHERE code=?) AND deleted=0', (code,)),
        ("""INSERT INTO textbook_unit(book_id,code,title,position,verified)
            SELECT b.id,value->>0,value->>1,value->>2,value->>3 FROM textbook_book b,json_each(?)
            WHERE b.code=? ON CONFLICT(book_id,code) DO UPDATE SET title=excluded.title,
            position=excluded.position,verified=excluded.verified,deleted=0""", (json.dumps(units, ensure_ascii=False), code)),
        ("""INSERT INTO textbook_entry(book_id,unit_id,code,position,content)
            SELECT b.id,u.id,j.value->>1,j.value->>2,j.value->>3
            FROM textbook_book b JOIN textbook_unit u ON u.book_id=b.id JOIN json_each(?) j ON u.code=(j.value->>0)
            WHERE b.code=? ON CONFLICT(book_id,code) DO UPDATE SET unit_id=excluded.unit_id,
            position=excluded.position,content=excluded.content,deleted=0""", (json.dumps(entries, ensure_ascii=False), code)),
    ]
    # D1 每个绑定字符串也有长度限制，按词条分段，仍在一次事务里提交。
    sql, _ = statements.pop()
    chunk = []
    size = 0
    for entry in entries:
        length = len(json.dumps(entry, ensure_ascii=False).encode())
        if length > 60000:
            raise HTTPException(422, '单条词条过长')
        if chunk and size + length > 60000:
            statements.append((sql, (json.dumps(chunk, ensure_ascii=False), code)))
            chunk, size = [], 0
        chunk.append(entry)
        size += length
    if chunk:
        statements.append((sql, (json.dumps(chunk, ensure_ascii=False), code)))
    try:
        await db.batch(statements)
    except Exception as error:
        raise HTTPException(409, '教材未更新，请重新预检') from error
    return {**summary, 'revision': revision + 1}
