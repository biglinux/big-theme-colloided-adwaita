## A Comprehensive Adwaita Theme Suite for Qt and KDE Plasma

In the wake of adwaita-qt's discontinuation, I embarked on a search for alternatives and stumbled upon [KvLibadwaita](https://github.com/GabePoel/KvLibadwaita), which has done a stellar job in crafting a Kvantum theme that mirrors the Adwaita theme's aesthetic for Qt applications.

Building upon KvLibadwaita, I've made several modifications and rebranded it as **BigAdwaitaRound**.

However, the quest didn't stop there. To align the window border theme, or the Kwin theme, with the Adwaita ambiance, I utilized the versatile and configurable [klassy](https://github.com/paulmcauley/klassy) and shared a preset that convincingly emulates the Adwaita theme.

The Plasma theme was the final piece of the puzzle. Drawing inspiration from how KvLibadwaita is a modification of the Colloid theme for Kvantum, I tweaked the Colloid Plasma theme. The modifications were minimal yet impactful, bringing it into closer harmony with Adwaita's look and feel.

For those interested in the complete Colloid theme for KDE Plasma, head over to [Colloid-kde](https://github.com/vinceliuice/Colloid-kde).

This suite aims to provide a cohesive and performance-friendly Adwaita experience across Qt and KDE Plasma environments.

## Plasma style

The SVGs under `usr/share/plasma/desktoptheme/big-colloided` are generated: edit
`tools/build-plasma-theme.py` and run it. They follow the system color scheme,
and use libadwaita's radii, control sizes and fill opacities, except tabs and
task items, which mark the active one with an accent line, and the panel, whose
ends are rounded and stretch with its thickness, from 20px up. Like libadwaita's
default look, unchecked controls and text fields have low contrast. The keyboard
focus ring and the panel task indicators aim for 3:1 but fall short on tinted
surfaces: hovered or active tasks, text fields, and dark popups and cards.
Popups, desktop widgets and the panel are more translucent when the compositor
offers blur (`translucent/`) than when it does not, with opaque copies under
`solid/` (except tooltips, which stay slightly translucent). Popup and widget
shadows are libadwaita's box-shadows, rasterized into the SVGs; the panel has
none. Elements the style does not ship come from Breeze.
