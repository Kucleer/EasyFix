"""EasyFix 的 Cloudflare 入口；接口适配期间默认不开放公共路由。"""

import hmac
import json
from fastapi import FastAPI, Request, Query
from workers import asgi
from auth import guard, router as auth_router
from catalog import router as catalog_router
from knowledge import router as knowledge_router
from scan import router as scan_router
from questions import router as questions_router
from word_focus import router as word_focus_router
from words import router as words_router
from readings import router as readings_router
from settings import router as settings_router
from analytics import router as analytics_router
from motivation import router as motivation_router
from targeted import router as targeted_router
from grading_scan import router as grading_scan_router
from practices import router as practices_router
from review import router as review_router
from reports import router as reports_router
from intake import router as intake_router
from papers import router as papers_router
from similar import router as similar_router
from starmap import router as starmap_router
from media import router as media_router
from weekly import router as weekly_router, run_scheduled
from home import router as home_router
from flip import router as flip_router
from accounts import router as accounts_router
from onboarding import router as onboarding_router
from textbooks import router as textbooks_router
from textbook_import import router as textbook_import_router
from word_scan import router as word_scan_router, expire_scans

app = FastAPI(title='EasyFix Cloudflare', docs_url=None, redoc_url=None, openapi_url=None)


class Default(asgi.entrypoint(app)):
    """后端入口：HTTP 请求原样继承 asgi.entrypoint(app) 生成的 fetch，只多一个定时入口。"""

    async def scheduled(self, controller, env, ctx):
        """Cron 触发（wrangler.jsonc 的 triggers.crons）：挑一个这期周报还没做完的学生推进一步，打印一行日志（北京时间周日 20:00–23:50 每 10 分钟一次）。"""
        # 用 self.env：和 HTTP 请求拿到的是同一个包装过的 env（D1 绑定由运行时转换参数）
        await run_scheduled(self.env)
        await expire_scans(self.env)


app.middleware('http')(guard)
app.include_router(auth_router)
app.include_router(motivation_router)
# 考点卷的固定路径 /api/practice-sets/targeted/... 要排在练习集的 /{practice_set_id} 之前
app.include_router(targeted_router)
app.include_router(grading_scan_router)
app.include_router(practices_router)
app.include_router(review_router)
app.include_router(reports_router)
app.include_router(intake_router)
app.include_router(papers_router)
app.include_router(similar_router)
app.include_router(starmap_router)
app.include_router(media_router)
app.include_router(weekly_router)
app.include_router(home_router)
# 翻一翻：固定路径 /api/flip/today（GET）写在同一模块里 /{question_id}（POST）之前
app.include_router(flip_router)
# 管理员接口：开家庭、加学生、停用（guard 里只放管理员进来）
app.include_router(accounts_router)
app.include_router(catalog_router)
app.include_router(knowledge_router)
app.include_router(scan_router)
app.include_router(questions_router)
app.include_router(word_focus_router)
app.include_router(onboarding_router)
app.include_router(textbooks_router)
app.include_router(textbook_import_router)
app.include_router(word_scan_router)
app.include_router(words_router)
app.include_router(readings_router)
app.include_router(settings_router)
app.include_router(analytics_router)


@app.get('/health')
async def health(request: Request):
    """提供不包含业务数据的存活检查。"""
    return {'status': 'ok', 'service': 'easyfix', 'migration_complete': str(getattr(request.scope['env'], 'MIGRATION_READY', '')).lower() == 'true'}
