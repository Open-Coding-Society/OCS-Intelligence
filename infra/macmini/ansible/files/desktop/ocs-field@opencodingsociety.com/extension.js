// OCS field: the mastermac's (#0) desktop background. A quiet grid of dots over the plain
// wallpaper; around the mouse they brighten and grow, under a soft warm glow, and settle back
// about 1.5 s after the mouse stops. It draws in the desktop's background layer (below every
// window) and only in the normal session: the lock screen shows the cluster dashboard instead.
// Managed by Ansible (infra/macmini/ansible/files/desktop/ocs-field@opencodingsociety.com/).
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const SPACING = 44;          // px between dots
const DOT = 4;               // dot size, px
const RADIUS = 230;          // how far the mouse reaches, px
const MAX_SCALE = 2.4;       // a dot right under the mouse
const BASE_OPACITY = 34;     // of 255: the quiet grid
const HOT_OPACITY = 235;
const GLOW = 560;            // glow diameter, px
const GLOW_OPACITY = 255;
const FRAME_MS = 16;         // while anything moves
const IDLE_MS = 120;         // otherwise, just watching the mouse
const AWAKE_US = 1_500_000;  // stay lit this long after the mouse stops

export default class OcsFieldExtension extends Extension {
    enable() {
        this._layer = new St.Widget({reactive: false});
        Main.layoutManager._backgroundGroup.add_child(this._layer);
        this._glow = new St.Widget({style_class: 'ocs-field-glow', width: GLOW, height: GLOW, opacity: 0, reactive: false});
        this._layer.add_child(this._glow);
        this._dots = [];
        this._build();
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._build());
        this._px = -1;
        this._py = -1;
        this._lastMove = 0;
        this._timer = 0;
        this._schedule(IDLE_MS);
    }

    disable() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        if (this._monitorsId)
            Main.layoutManager.disconnect(this._monitorsId);
        this._monitorsId = 0;
        this._layer?.destroy();
        this._layer = null;
        this._glow = null;
        this._dots = null;
    }

    _build() {
        for (const d of this._dots)
            d.actor.destroy();
        this._dots = [];
        for (const m of Main.layoutManager.monitors) {
            const cols = Math.floor(m.width / SPACING);
            const rows = Math.floor(m.height / SPACING);
            const ox = m.x + (m.width - (cols - 1) * SPACING) / 2;
            const oy = m.y + (m.height - (rows - 1) * SPACING) / 2;
            for (let r = 0; r < rows; r++) {
                for (let c = 0; c < cols; c++) {
                    const x = ox + c * SPACING, y = oy + r * SPACING;
                    const actor = new St.Widget({
                        style_class: 'ocs-field-dot', width: DOT, height: DOT,
                        x: Math.round(x - DOT / 2), y: Math.round(y - DOT / 2),
                        opacity: BASE_OPACITY, reactive: false,
                    });
                    actor.set_pivot_point(0.5, 0.5);
                    this._layer.add_child(actor);
                    this._dots.push({actor, x, y, level: 0});
                }
            }
        }
    }

    _schedule(ms) {
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            this._timer = 0;
            if (this._layer)
                this._schedule(this._tick() ? FRAME_MS : IDLE_MS);
            return GLib.SOURCE_REMOVE;
        });
    }

    // One frame. Returns true while something is still moving.
    _tick() {
        const [px, py] = global.get_pointer();
        const now = GLib.get_monotonic_time();
        if (px !== this._px || py !== this._py) {
            this._px = px;
            this._py = py;
            this._lastMove = now;
            this._glow.set_position(px - GLOW / 2, py - GLOW / 2);
        }
        const awake = now - this._lastMove < AWAKE_US;
        let moving = false;
        const r2 = RADIUS * RADIUS;
        for (const d of this._dots) {
            let target = 0;
            if (awake) {
                const dx = d.x - px, dy = d.y - py, dist2 = dx * dx + dy * dy;
                if (dist2 < r2) {
                    const t = 1 - Math.sqrt(dist2) / RADIUS;
                    target = t * t * (3 - 2 * t);          // smoothstep
                }
            }
            if (target === 0 && d.level === 0)
                continue;
            d.level += (target - d.level) * (target > d.level ? 0.35 : 0.07);
            if (Math.abs(d.level - target) < 0.004)
                d.level = target;
            else
                moving = true;
            d.actor.opacity = Math.round(BASE_OPACITY + (HOT_OPACITY - BASE_OPACITY) * d.level);
            const s = 1 + (MAX_SCALE - 1) * d.level;
            d.actor.set_scale(s, s);
        }
        const glowTarget = awake ? GLOW_OPACITY : 0;
        const g = this._glow.opacity;
        if (g !== glowTarget) {
            const next = g + (glowTarget - g) * (glowTarget > g ? 0.3 : 0.06);
            this._glow.opacity = Math.abs(next - glowTarget) < 2 ? glowTarget : Math.round(next);
            moving = true;
        }
        return moving || awake;
    }
}
