"""Which sound suits which preset."""


def sound_for(t):
    """The sound pack file that suits a preset, or None."""
    n = t.name[3:]
    for key, s in (("Whip Left", "Whoosh/Whoosh Right To Left"), ("Whip Right", "Whoosh/Whoosh Left To Right"), ("Whip", "Whoosh/Whoosh Fast"),
                   ("Push", "Whoosh/Whoosh Soft"), ("Zoom Through", "Whoosh/Whoosh Deep"), ("Zoom Back", "Whoosh/Whoosh Deep"),
                   ("Pan", None), ("Slow Zoom", None), ("Spin", "Whoosh/Spin Whirr"), ("Colour Flash", "Click/Camera Shutter"),
                   ("Warm Leak", "Texture/Warm Glow"), ("Liquid", "Texture/Liquid"), ("Colour Panels", "Whoosh/Whoosh Double"),
                   ("Ring Reveal", "Whoosh/Whoosh Airy"), ("Blinds", "Interface/Slide"), ("Bounce", "Pop/Bounce"), ("Letter Pop", "Pop/Bubble"),
                   ("Pop", "Pop/Pop Soft"), ("Slide", "Interface/Slide"), ("Scale Down", "Impact/Impact Tight"), ("Typewriter", "Click/Typing Run"),
                   ("Letter Drop", "Pop/Bounce"), ("Letter", "Texture/Shimmer"), ("Label Tag", "Pop/Pop High"), ("Pill", "Pop/Pop High"),
                   ("Lower Third", "Interface/Slide"), ("Two Line", "Whoosh/Whoosh Soft"), ("Ring Burst", "Pop/Pop Deep")):
        if key in n: return s and s + ".wav"
