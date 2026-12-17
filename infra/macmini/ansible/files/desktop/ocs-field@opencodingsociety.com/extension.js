// OCS field: the mastermac's (#0) desktop background. A quiet grid of dots over the plain
// wallpaper; around the mouse they brighten and grow, under a soft warm glow, and settle back
// about 1.5 s after the mouse stops. It draws just above the desktop background (below every
// window). The lock screen covers it (the lock screen shows the cluster dashboard).
//
// Cost (#0, Haswell iGPU, 2026-12-17): the first version made ~1,100 styled widgets and rebuilt
// them on every unlock, which took ~13 s at 100% of a core. Now the quiet grid is one Cairo
// drawing per monitor, painted once, and only a pool of POOL dots near the mouse is animated.
// The extension also stays loaded on the lock screen (paused), so unlocking rebuilds nothing.
// Managed by Ansible (infra/macmini/ansible/files/desktop/ocs-field@opencodingsociety.com/).
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const SPACING = 44;          // px between dots
const DOT = 4;               // dot diameter, px
const RADIUS = 230;          // how far the mouse reaches, px
const MAX_SCALE = 2.4;       // a dot right under the mouse
const BASE_ALPHA = 0.13;     // the quiet grid
const HOT_OPACITY = 235;     // of 255, a lit dot at full level
const POOL = 220;            // animated dots available at once
const GLOW = 560;            // glow diameter, px
const FRAME_MS = 16;         // while anything moves
const IDLE_MS = 120;         // otherwise, just watching the mouse
const LOCKED_MS = 1000;      // on the lock screen: nothing to draw
const AWAKE_US = 1_500_000;  // stay lit this long after the mouse stops

export default class OcsFieldExtension extends Extension {
    enable() {
        // Just above the desktop's background group, not inside it: still below every window,
        // but blur-my-shell's static panel/dock blur (made from the background group) doesn't
        // see the dots, so it isn't recomputed whenever they change.
        this._layer = new St.Widget({reactive: false});
        global.window_group.insert_child_above(this._layer, Main.layoutManager._backgroundGroup);
        this._grids = [];
        this._glow = new St.Widget({style_class: 'ocs-field-glow', width: GLOW, height: GLOW, opacity: 0, reactive: false});
        this._pool = [];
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
        this._pool = null;
        this._grids = null;
    }

    _build() {
        this._layer.destroy_all_children();
        this._grids = [];
        const xs = [], ys = [];
        for (const m of Main.layoutManager.monitors) {
            const cols = Math.floor(m.width / SPACING), rows = Math.floor(m.height / SPACING);
            const ox = (m.width - (cols - 1) * SPACING) / 2, oy = (m.height - (rows - 1) * SPACING) / 2;
            const area = new St.DrawingArea({x: m.x, y: m.y, width: m.width, height: m.height, reactive: false});
            area.connect('repaint', a => {
                const cr = a.get_context();
                cr.setSourceRGBA(205 / 255, 214 / 255, 244 / 255, BASE_ALPHA);
                for (let r = 0; r < rows; r++) {
                    for (let c = 0; c < cols; c++) {
                        cr.arc(ox + c * SPACING, oy + r * SPACING, DOT / 2, 0, 2 * Math.PI);
                        cr.fill();
                    }
                }
                cr.$dispose();
            });
            this._layer.add_child(area);
            this._grids.push(area);
            for (let r = 0; r < rows; r++) {
                for (let c = 0; c < cols; c++) {
                    xs.push(m.x + ox + c * SPACING);
                    ys.push(m.y + oy + r * SPACING);
                }
            }
        }
        this._xs = Float32Array.from(xs);
        this._ys = Float32Array.from(ys);
        this._level = new Float32Array(xs.length);
        this._layer.add_child(this._glow);
        this._pool = [];
        for (let i = 0; i < POOL; i++) {
            const dot = new St.Widget({style_class: 'ocs-field-dot', width: DOT, height: DOT, reactive: false, visible: false});
            dot.set_pivot_point(0.5, 0.5);
            this._layer.add_child(dot);
            this._pool.push(dot);
        }
    }

    _schedule(ms) {
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            this._timer = 0;
            if (!this._layer)
                return GLib.SOURCE_REMOVE;
            if (Main.sessionMode.isLocked)
                this._schedule(LOCKED_MS);
            else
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
        const xs = this._xs, ys = this._ys, level = this._level, r2 = RADIUS * RADIUS;
        let moving = false, used = 0;
        for (let i = 0; i < level.length; i++) {
            let target = 0;
            if (awake) {
                const dx = xs[i] - px, dy = ys[i] - py, dist2 = dx * dx + dy * dy;
                if (dist2 < r2) {
                    const t = 1 - Math.sqrt(dist2) / RADIUS;
                    target = t * t * (3 - 2 * t);          // smoothstep
                }
            }
            let l = level[i];
            if (target === 0 && l === 0)
                continue;
            l += (target - l) * (target > l ? 0.35 : 0.07);
            if (Math.abs(l - target) < 0.004)
                l = target;
            else
                moving = true;
            level[i] = l;
            if (l > 0 && used < POOL) {
                const dot = this._pool[used++];
                dot.set_position(Math.round(xs[i] - DOT / 2), Math.round(ys[i] - DOT / 2));
                dot.opacity = Math.round(HOT_OPACITY * l);
                const s = 1 + (MAX_SCALE - 1) * l;
                dot.set_scale(s, s);
                dot.visible = true;
            }
        }
        for (let i = used; i < POOL && this._pool[i].visible; i++)
            this._pool[i].visible = false;
        const glowTarget = awake ? 255 : 0, g = this._glow.opacity;
        if (g !== glowTarget) {
            // Ease toward the target, but always by at least 1: rounding a small eased step
            // back to the same value stalled the fade-out near 8 and kept this at 60 fps forever.
            const step = Math.max(1, Math.round(Math.abs(glowTarget - g) * (glowTarget > g ? 0.3 : 0.06)));
            this._glow.opacity = glowTarget > g ? Math.min(glowTarget, g + step) : Math.max(glowTarget, g - step);
            moving = true;
        }
        return moving || awake;
    }
}
