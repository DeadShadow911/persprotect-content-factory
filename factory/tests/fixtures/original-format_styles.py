def format_styles(presets, fmt_id):
    """Photo styles a person format may use (presets/formats.json → styles); default: every photo style."""
    allowed = presets["formats"][fmt_id].get("styles") or PHOTO_STYLES
    return [s for s in allowed if s in presets["styles"]] or PHOTO_STYLES


