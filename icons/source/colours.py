"""The colours of the family, and which folder wears which."""

# As seen in the finished picture: front panel, back panel, the light that washes up the back, the pale ledge and mark.
COLOURS = {
    # these eight also come as plain folders
    "saffron":  ("#a67112", "#ba832b", "#f7cf6a", "#fffbf0"),
    "coral":    ("#bd6153", "#d27365", "#f1ac87", "#fff5ee"),
    "rose":     ("#a3485e", "#b65b70", "#ea9d92", "#fff3f2"),
    "plum":     ("#7c4f95", "#8e61a8", "#d69dbd", "#faf4fc"),
    "indigo":   ("#4866b8", "#5978cd", "#a6b0e6", "#f3f5fe"),
    "teal":     ("#237273", "#388486", "#8ccdb8", "#f0faf6"),
    "leaf":     ("#4d7638", "#5e8948", "#bfd384", "#f7faee"),
    "stone":    ("#8f887e", "#a39a8f", "#ecd9b9", "#fcf9f3"),
    # these five only carry a mark, so that all twelve marked folders differ in colour too
    "sky":      ("#3c7ea3", "#4e8fb5", "#a2d6d8", "#f0f8fb"),
    "slate":    ("#5e6c7b", "#6e7d8d", "#b9c9d8", "#f4f7fa"),
    "cocoa":    ("#83624f", "#957260", "#e5b991", "#fdf6ef"),
    "mulberry": ("#985782", "#aa6893", "#e6a8b2", "#fdf3f7"),
    "sand":     ("#ab815a", "#be946c", "#f5d3a0", "#fffaf1"),
}

# What goes into the material (linear RGB: front, back, light) so that the render shows the colours above.
# Lamps and tone mapping shift every colour a little, so these were measured from test renders.
# A new or changed colour needs its own: start from the wanted colour, render, and correct by the difference.
DYE = {
    "saffron":  ((.39756, .18015, .01607), (.43702, .21718, .03901), (.64279, .47875, .06574)),
    "coral":    ((.54086, .14711, .11250), (.55014, .16744, .13368), (.49117, .26602, .15910)),
    "rose":     ((.39505, .09252, .13809), (.40857, .11116, .16132), (.36231, .17887, .16119)),
    "plum":     ((.22881, .10646, .32880), (.24810, .12410, .35529), (.30997, .17390, .25912)),
    "indigo":   ((.09241, .16125, .50606), (.11071, .18907, .55628), (.18965, .22403, .40084)),
    "teal":     ((.03888, .19151, .19346), (.05594, .22348, .23178), (.12967, .30463, .26481)),
    "leaf":     ((.10114, .20962, .06521), (.11781, .23841, .07917), (.25342, .32666, .13819)),
    "stone":    ((.30221, .27501, .23498), (.33669, .30436, .26415), (.42510, .38235, .29807)),
    "sky":      ((.07325, .23709, .39353), (.09028, .26499, .42723), (.18096, .34026, .35744)),
    "slate":    ((.13900, .17761, .22433), (.15779, .20106, .25343), (.23670, .30346, .38656)),
    "cocoa":    ((.25507, .15018, .10399), (.28132, .17041, .12534), (.36831, .25829, .16868)),
    "mulberry": ((.34293, .12315, .25064), (.36834, .14435, .28077), (.35910, .20853, .24385)),
    "sand":     ((.43688, .24842, .12818), (.47267, .28576, .15655), (.48077, .38559, .23583)),
}

PLAIN = list(COLOURS)[:8]
ICONS = {name: name for name in PLAIN} | dict(
    code="indigo", music="rose", pictures="teal", videos="plum", documents="sky", downloads="leaf",
    games="coral", work="cocoa", study="mulberry", home="sand", ideas="saffron", private="slate")
