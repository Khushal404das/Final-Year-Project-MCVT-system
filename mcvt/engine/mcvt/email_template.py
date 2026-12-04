"""Journey-video email: subject, plain text and a styled HTML version.

Email apps ignore most modern CSS, so the HTML uses tables and inline styles only (works in Gmail,
Outlook and phone mail apps). The vehicle thumbnail is embedded as an inline image (cid:), not loaded
from a server, so it shows without "display images" prompts for external content.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from html import escape

from .config import format_clock

BRAND = "MCVT Vision"
INK, MUTED, LINE, ACCENT, ACCENT_DARK, HEAD = "#0f172a", "#64748b", "#e2e8f0", "#0891b2", "#0e7490", "#0b1220"
STOP_COLORS = ("#0891b2", "#7c3aed", "#db2777", "#ea580c", "#16a34a", "#2563eb")
FONT = "font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
MONO = "font-family:Consolas,'SFMono-Regular',Menlo,monospace;"


@dataclass
class Stop:
    """One camera visit on the journey (consecutive pieces of one camera are joined)."""

    camera: str
    seconds: float                 # time of this camera in the video
    clock_from: float | None = None  # shared camera clock (seconds of the day)
    clock_to: float | None = None


@dataclass
class Journey:
    gid: str
    stops: list[Stop]
    duration: float
    segments: int
    request_id: int
    vtype: str | None = None
    color: str | None = None
    video_name: str = ""
    video_mb: float = 0.0
    attached: bool = True
    limit_mb: float = 25.0
    has_thumb: bool = False
    camera_names: dict[str, str] = field(default_factory=dict)
    sent_at: datetime = field(default_factory=datetime.now)


def fmt_duration(s: float) -> str:
    s = max(0, round(s))
    return f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


def route(j: Journey) -> str:
    return " → ".join(s.camera for s in j.stops)


def _clock(a: float | None, b: float | None) -> str:
    if a is None:
        return ""
    return format_clock(a) + (f" – {format_clock(b)}" if b is not None and round(b) != round(a) else "")


def _describe(j: Journey) -> str:
    return " ".join(x for x in (j.color, j.vtype) if x) or "vehicle"


def subject(j: Journey, template: str | None = None) -> str:
    template = template or "MCVT journey video: {gid} ({route}, {duration})"
    values = {"gid": j.gid, "route": route(j), "duration": fmt_duration(j.duration),
              "cameras": len({s.camera for s in j.stops}), "vehicle": _describe(j)}
    try:
        return template.format(**values)
    except (KeyError, IndexError, ValueError):
        return f"MCVT journey video: {j.gid} ({values['route']}, {values['duration']})"


def text(j: Journey) -> str:
    cams = len({s.camera for s in j.stops})
    lines = [f"{BRAND} - journey video ready", "",
             f"Vehicle {j.gid} ({_describe(j)}) was followed across {cams} camera{'s' if cams != 1 else ''}.", "",
             f"Route:    {route(j)}",
             f"Length:   {fmt_duration(j.duration)} ({j.segments} segment{'s' if j.segments != 1 else ''})", "",
             "Camera visits (shared camera clock):"]
    for i, s in enumerate(j.stops, 1):
        lines.append(f"  {i}. {s.camera:<4} {_clock(s.clock_from, s.clock_to):<21} {fmt_duration(s.seconds)} in the video")
    lines.append("")
    lines.append(f"The video is attached: {j.video_name} ({j.video_mb:.1f} MB)." if j.attached else
                 f"The video ({j.video_mb:.1f} MB) is larger than the {j.limit_mb:.0f} MB email limit, so it is not "
                 "attached. Open the MCVT dashboard, Requests tab, to watch or download it.")
    lines += ["", f"Request #{j.request_id} - sent {j.sent_at:%d %b %Y, %H:%M}.",
              "Sent automatically by the MCVT multi-camera vehicle tracking system. Please do not reply."]
    return "\n".join(lines)


def _wrap(preheader: str, inner: str, footer: str, badge: str = "Journey video") -> str:
    """Page frame: grey background, white card with the dark brand header, footer under the card."""
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{escape(BRAND)}</title></head>
<body style="margin:0;padding:0;background:#eef2f7;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef2f7;">
<tr><td align="center" style="padding:28px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:14px;overflow:hidden;border:1px solid {LINE};">
<tr><td style="background:{HEAD};padding:20px 28px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
    <td style="{FONT}font-size:20px;font-weight:700;color:#22d3ee;letter-spacing:.2px;">&#9673; {escape(BRAND)}
      <div style="{FONT}font-size:12px;font-weight:400;color:#94a3b8;letter-spacing:.3px;margin-top:2px;">Multi-Camera Vehicle Tracking</div></td>
    <td align="right" style="{FONT}"><span style="display:inline-block;border:1px solid #155e75;color:#67e8f9;font-size:11px;font-weight:600;letter-spacing:.8px;text-transform:uppercase;padding:5px 10px;border-radius:999px;">{escape(badge)}</span></td>
  </tr></table>
</td></tr>
{inner}
</table>
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;">
<tr><td style="{FONT}font-size:12px;line-height:18px;color:{MUTED};padding:16px 28px;text-align:center;">{footer}</td></tr>
</table>
</td></tr></table>
</body></html>"""


def html(j: Journey, thumb_cid: str = "vehicle-thumb") -> str:
    cams = len({s.camera for s in j.stops})
    # vehicle card: thumbnail + id + type/colour chips
    chip = (lambda t: f'<span style="display:inline-block;background:#f1f5f9;border:1px solid {LINE};color:{INK};'
                      f'font-size:12px;padding:3px 9px;border-radius:999px;margin:0 6px 6px 0;">{escape(t)}</span>')
    chips = "".join(chip(t.capitalize()) for t in (j.vtype, j.color) if t)
    thumb = (f'<td width="132" valign="top" style="padding-right:16px;"><img src="cid:{thumb_cid}" width="132" '
             f'alt="Vehicle {escape(j.gid)}" style="display:block;width:132px;height:auto;border-radius:8px;'
             f'border:1px solid {LINE};"></td>') if j.has_thumb else ""
    stats = "".join(
        f'<td width="33%" align="center" style="padding:14px 6px;{"border-left:1px solid " + LINE + ";" if i else ""}">'
        f'<div style="{FONT}font-size:22px;font-weight:700;color:{INK};">{escape(v)}</div>'
        f'<div style="{FONT}font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:{MUTED};margin-top:2px;">{escape(k)}</div></td>'
        for i, (k, v) in enumerate((("Video length", fmt_duration(j.duration)),
                                    ("Cameras", str(cams)), ("Segments", str(j.segments)))))
    # route: one row per camera visit, numbered and colour-coded like the dashboard
    rows = []
    for i, s in enumerate(j.stops):
        color = STOP_COLORS[i % len(STOP_COLORS)]
        name = j.camera_names.get(s.camera)
        name_html = f' <span style="color:{MUTED};font-weight:400;">· {escape(name)}</span>' if name and name != s.camera else ""
        last = i == len(j.stops) - 1
        rows.append(f"""<tr>
  <td width="34" valign="top" style="padding:0 0 {0 if last else 14}px 0;">
    <div style="width:26px;height:26px;line-height:26px;border-radius:13px;background:{color};color:#ffffff;text-align:center;{FONT}font-size:12px;font-weight:700;">{i + 1}</div></td>
  <td valign="top" style="{FONT}padding:2px 0 {0 if last else 14}px 0;">
    <div style="font-size:15px;font-weight:700;color:{INK};">Camera {escape(s.camera)}{name_html}</div>
    <div style="font-size:13px;color:{MUTED};margin-top:2px;"><span style="{MONO}color:{INK};">{escape(_clock(s.clock_from, s.clock_to)) or "&nbsp;"}</span>
      &nbsp;·&nbsp; {escape(fmt_duration(s.seconds))} in the video</div></td>
</tr>""")
    if j.attached:
        note = (f'<td style="background:#ecfeff;border:1px solid #a5f3fc;border-radius:10px;padding:14px 16px;{FONT}font-size:14px;color:{INK};">'
                f'&#128206; <b>Video attached:</b> <span style="{MONO}">{escape(j.video_name)}</span> '
                f'<span style="color:{MUTED};">({j.video_mb:.1f} MB, H.264 MP4)</span></td>')
    else:
        note = (f'<td style="background:#fff7ed;border:1px solid #fed7aa;border-radius:10px;padding:14px 16px;{FONT}font-size:14px;color:{INK};">'
                f'<b>Video not attached:</b> it is {j.video_mb:.1f} MB, larger than the {j.limit_mb:.0f} MB email limit. '
                f'Open the MCVT dashboard, <b>Requests</b> tab, to watch or download it.</td>')
    inner = f"""
<tr><td style="padding:28px 28px 8px 28px;{FONT}">
  <h1 style="margin:0 0 8px 0;font-size:24px;line-height:30px;color:{INK};font-weight:700;">Journey video ready</h1>
  <p style="margin:0;font-size:15px;line-height:23px;color:#334155;">Vehicle <b style="{MONO}">{escape(j.gid)}</b> was followed across
  <b>{cams} camera{'s' if cams != 1 else ''}</b>. Every clip it appeared in was joined in time order, with each moment taken from the best camera.</p>
</td></tr>
<tr><td style="padding:18px 28px 0 28px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid {LINE};border-radius:12px;"><tr><td style="padding:16px;">
    <table role="presentation" cellpadding="0" cellspacing="0"><tr>{thumb}
      <td valign="top" style="{FONT}">
        <div style="font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:{MUTED};">Global vehicle ID</div>
        <div style="{MONO}font-size:26px;font-weight:700;color:{ACCENT_DARK};margin:2px 0 10px 0;">{escape(j.gid)}</div>
        <div>{chips}</div>
      </td></tr></table>
  </td></tr></table>
</td></tr>
<tr><td style="padding:16px 28px 0 28px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f8fafc;border:1px solid {LINE};border-radius:12px;"><tr>{stats}</tr></table>
</td></tr>
<tr><td style="padding:24px 28px 0 28px;{FONT}">
  <div style="font-size:12px;letter-spacing:.8px;text-transform:uppercase;color:{MUTED};font-weight:600;margin-bottom:6px;">Route</div>
  <div style="font-size:16px;font-weight:700;color:{INK};{MONO}margin-bottom:16px;">{escape(route(j))}</div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(rows)}</table>
  <div style="font-size:12px;color:{MUTED};margin-top:12px;">Times are on the shared camera clock shown on every camera.</div>
</td></tr>
<tr><td style="padding:22px 28px 28px 28px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{note}</tr></table></td></tr>"""
    footer = (f"Request #{j.request_id} &nbsp;·&nbsp; sent {j.sent_at:%d %b %Y, %H:%M}<br>"
              f"Sent automatically by the {escape(BRAND)} multi-camera vehicle tracking system. Please do not reply.")
    return _wrap(f"{j.gid}: {route(j)} · {fmt_duration(j.duration)} journey video", inner, footer)


def test_html(sender: str) -> str:
    inner = f"""
<tr><td style="padding:28px;{FONT}">
  <h1 style="margin:0 0 8px 0;font-size:24px;line-height:30px;color:{INK};font-weight:700;">Email is working</h1>
  <p style="margin:0 0 16px 0;font-size:15px;line-height:23px;color:#334155;">This is a test from the {escape(BRAND)} system.
  Journey videos requested on the dashboard will be sent from this account:</p>
  <div style="{MONO}font-size:15px;color:{ACCENT_DARK};background:#ecfeff;border:1px solid #a5f3fc;border-radius:10px;padding:12px 14px;">{escape(sender)}</div>
</td></tr>"""
    return _wrap("MCVT email test - email delivery is set up", inner,
                 f"Sent by the {escape(BRAND)} email setup ({datetime.now():%d %b %Y, %H:%M}).", badge="Email test")
