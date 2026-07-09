"""SMTP 邮件发送：默认走 QQ 邮箱 SSL 465。

QQ 邮箱使用步骤：
1. 打开 QQ 邮箱网页 → 设置 → 账户
2. 开启 "POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV 服务" 中的 "SMTP 服务"
3. 生成"授权码"（不是 QQ 密码），16 位字符
4. .env 里：
   SMTP_USER=xxxxxxxx@qq.com
   SMTP_PASSWORD=授权码
"""
from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr

import certifi

from app.config import settings

logger = logging.getLogger(__name__)


def _ssl_context() -> ssl.SSLContext:
    """用 certifi 提供的 CA bundle 建 SSL context，
    避免 macOS 上 python.org 版 Python 找不到系统 CA 的问题。"""
    return ssl.create_default_context(cafile=certifi.where())


class EmailError(RuntimeError):
    pass


def _build_message(to: str, subject: str, html_body: str) -> MIMEText:
    msg = MIMEText(html_body, "html", "utf-8")
    msg["From"] = formataddr(
        (str(Header(settings.smtp_sender_name, "utf-8")), settings.smtp_user)
    )
    msg["To"] = to
    msg["Subject"] = Header(subject, "utf-8")
    return msg


def _send_sync(to: str, subject: str, html_body: str) -> None:
    if not settings.smtp_user or not settings.smtp_password:
        raise EmailError("SMTP_USER / SMTP_PASSWORD 未配置，请在 backend/.env 中填入")

    msg = _build_message(to, subject, html_body)
    try:
        if settings.smtp_ssl:
            ctx = _ssl_context()
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ctx, timeout=15) as server:
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, [to], msg.as_string())
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.starttls(context=_ssl_context())
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, [to], msg.as_string())
    except smtplib.SMTPAuthenticationError as e:
        raise EmailError(f"SMTP 鉴权失败（授权码不对？）：{e}") from e
    except smtplib.SMTPException as e:
        raise EmailError(f"SMTP 发送失败：{e}") from e
    except OSError as e:
        raise EmailError(f"网络异常：{e}") from e


async def send_email(to: str, subject: str, html_body: str) -> None:
    """异步入口。内部用线程池跑同步 smtplib。"""
    await asyncio.to_thread(_send_sync, to, subject, html_body)


def render_code_email(code: str, ttl_minutes: int) -> tuple[str, str]:
    """返回 (subject, html_body)。"""
    subject = f"【高考志愿填报助手】你的验证码：{code}"
    html = f"""
<div style="max-width:480px;margin:0 auto;padding:32px 24px;font-family:-apple-system,'Helvetica Neue',Arial,sans-serif;color:#1e293b;">
  <div style="text-align:center;font-size:20px;font-weight:700;margin-bottom:12px;color:#ea580c;">
    高考志愿填报助手
  </div>
  <div style="text-align:center;font-size:13px;color:#64748b;margin-bottom:28px;">
    邮箱验证码
  </div>
  <div style="background:linear-gradient(135deg,#fff7ed,#ffedd5);
              padding:20px 24px;border-radius:12px;text-align:center;
              border:1px solid #fed7aa;">
    <div style="font-size:12px;color:#9a3412;margin-bottom:6px;">你的验证码</div>
    <div style="font-size:34px;font-weight:800;letter-spacing:10px;color:#ea580c;
                font-family:'SF Mono',Menlo,Consolas,monospace;">
      {code}
    </div>
  </div>
  <div style="margin-top:24px;font-size:13px;color:#475569;line-height:1.7;">
    <p>请在 <b>{ttl_minutes} 分钟</b>内使用，验证码仅本次有效。</p>
    <p style="color:#94a3b8;">如非本人操作，请忽略此邮件。</p>
  </div>
  <div style="margin-top:24px;padding-top:16px;border-top:1px solid #e2e8f0;
              font-size:11px;color:#94a3b8;text-align:center;">
    此邮件由系统自动发送，请勿回复
  </div>
</div>
""".strip()
    return subject, html
