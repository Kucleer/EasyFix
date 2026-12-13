"""学生入门状态由实际学习记录和显式偏好共同决定。"""

from fastapi import APIRouter, HTTPException, Request

from database import Database
from question_scope import current_student_id, counted, stem_ready

router = APIRouter()


async def onboarding_progress(db, student_id):
    """一次查询读取偏好、真实默写与错题出卷记录。"""
    row = await db.first(f"""SELECT
          COALESCE((SELECT state FROM student_onboarding WHERE student_id=?1 AND deleted=0),'open') AS state,
          EXISTS(SELECT 1 FROM word_review_log l JOIN word w ON w.id=l.word_id
             WHERE w.student_id=?1 AND l.review_type=1 AND l.deleted=0) AS dictated,
          EXISTS(SELECT 1 FROM practice_set p WHERE p.student_id=?1 AND p.deleted=0 AND p.source_type='question'
             AND p.total_questions>0) AS created_paper,
          EXISTS(SELECT 1 FROM word w WHERE w.student_id=?1 AND w.deleted=0) AS has_words,
          EXISTS(SELECT 1 FROM question q WHERE q.student_id=?1 AND q.deleted=0 AND q.review_status='pending') AS pending,
          EXISTS(SELECT 1 FROM question q WHERE q.student_id=?1 AND {counted('q')} AND {stem_ready('q')}) AS can_practice
          """, (student_id,))
    return {**row, 'completed': bool(row['dictated'] or row['created_paper']),
            'show': row['state'] == 'reopened' or (
                row['state'] == 'open' and not (row['dictated'] or row['created_paper']))}


@router.put('/api/me/onboarding')
async def change_onboarding(request: Request):
    """显式保存收起、关闭或重开状态。"""
    payload = await request.json()
    state = payload.get('state') if isinstance(payload, dict) else None
    if state not in ('collapsed', 'dismissed', 'reopened', 'open'):
        raise HTTPException(422, '入门状态无效')
    db = Database(request.scope['env'].DB)
    student_id = current_student_id(request)
    # 重开只保留当前显示。已完成项继续由实际记录判定。
    await db.run('''INSERT INTO student_onboarding(student_id,state) VALUES(?,?)
        ON CONFLICT(student_id) DO UPDATE SET state=excluded.state,deleted=0''', (student_id, state))
    return await onboarding_progress(db, student_id)
