def default_style(fmt_id):
    if fmt_id in ("alert_card", "chat_screenshot"):
        return "screenshot_ui"
    if fmt_id in ("before_after", "casting_card", "meme_text"):
        return "flat_illustration"
    return "iphone_ugc"


