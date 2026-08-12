#!/usr/bin/env python3
import gi
import subprocess
import os
import json

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gdk, GLib, Gio


class PulseAudioManager:
    @staticmethod
    def run_command(cmd):
        try:
            return subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode('utf-8')
        except (subprocess.CalledProcessError, FileNotFoundError):
            return ""

    @staticmethod
    def get_sinks():
        output = PulseAudioManager.run_command(["pactl", "--format=json", "list", "sinks"])
        if output.strip():
            try:
                data = json.loads(output)
                sinks = []
                for item in data:
                    name = item.get("name")
                    vol_pct = 100
                    vol_data = item.get("volume", {})
                    if vol_data:
                        pct_str = list(vol_data.values())[0].get("value_percent", "100%")
                        try: vol_pct = int(pct_str.rstrip("%"))
                        except ValueError: pass
                    sinks.append({
                        "id": str(item.get("index", "")), "name": name,
                        "description": item.get("description", name),
                        "mute": item.get("mute", False), "volume": vol_pct,
                        "state": item.get("state", "SUSPENDED")
                    })
                return sinks
            except Exception: pass

        output = PulseAudioManager.run_command(["pactl", "list", "sinks"])
        sinks, cur = [], {}
        for line in output.split('\n'):
            line = line.strip()
            if line.startswith('Sink #'):
                if cur: sinks.append(cur)
                cur = {"id": line.split('#')[1], "volume": 100, "mute": False, "state": "SUSPENDED"}
            elif line.startswith('Name:'): cur['name'] = line.split('Name:')[1].strip()
            elif line.startswith('Description:'): cur['description'] = line.split('Description:')[1].strip()
            elif line.startswith('State:'): cur['state'] = line.split('State:')[1].strip()
            elif line.startswith('Mute:'): cur['mute'] = 'yes' in line
            elif line.startswith('Volume:'):
                parts = line.split('/')
                if len(parts) > 1:
                    try: cur['volume'] = int(parts[1].strip().split('%')[0])
                    except ValueError: pass
        if cur: sinks.append(cur)
        return sinks

    @staticmethod
    def get_combined_modules():
        output = PulseAudioManager.run_command(["pactl", "list", "modules"])
        modules, cur = [], {}
        for line in output.split('\n'):
            line = line.strip()
            if line.startswith('Module #'):
                if cur and cur.get('name') == 'module-combine-sink': modules.append(cur)
                cur = {"id": line.split('#')[1]}
            elif line.startswith('Name:'): cur['name'] = line.split('Name:')[1].strip()
            elif line.startswith('Argument:'):
                args = {}
                for part in line.split('Argument:')[1].strip().split():
                    if '=' in part: k, v = part.split('=', 1); args[k] = v
                cur['arguments'] = args
        if cur and cur.get('name') == 'module-combine-sink': modules.append(cur)
        return modules

    @staticmethod
    def get_default_sink():
        return PulseAudioManager.run_command(["pactl", "get-default-sink"]).strip()

    @staticmethod
    def create_combined(slaves):
        import time
        name = f"combined_{int(time.time())}"
        PulseAudioManager.run_command([
            "pactl", "load-module", "module-combine-sink",
            f"sink_name={name}",
            f"sink_properties=device.description=Combined_{len(slaves)}_Outputs",
            f"slaves={','.join(slaves)}"
        ])

    @staticmethod
    def delete_combined(module_id):
        PulseAudioManager.run_command(["pactl", "unload-module", str(module_id)])

    @staticmethod
    def set_default(sink_name):
        PulseAudioManager.run_command(["pactl", "set-default-sink", sink_name])

    @staticmethod
    def set_sink_volume_async(sink_name, volume_percent):
        try: subprocess.Popen(["pactl", "set-sink-volume", sink_name, f"{int(volume_percent)}%"])
        except Exception: pass


class AudioBridgeWindow(Gtk.ApplicationWindow):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.set_default_size(540, 720)
        self.set_title("AudioBridge")
        self.add_css_class("app-window")

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # ── Header Bar ──
        hbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        hbar.add_css_class("header-bar-custom")

        logo_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        logo_box.set_hexpand(True)
        logo_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        l1 = Gtk.Label(label="Audio"); l1.add_css_class("app-logo-dim")
        l2 = Gtk.Label(label="Bridge"); l2.add_css_class("app-logo")
        logo_row.append(l1); logo_row.append(l2)
        logo_box.append(logo_row)
        sub = Gtk.Label(label="Combine & stream audio to multiple outputs"); sub.set_halign(Gtk.Align.START)
        sub.add_css_class("header-subtitle"); logo_box.append(sub)
        hbar.append(logo_box)

        refresh_btn = Gtk.Button(label="⟳ Refresh"); refresh_btn.add_css_class("btn-refresh")
        refresh_btn.set_valign(Gtk.Align.CENTER)
        refresh_btn.connect("clicked", self.refresh_data)
        hbar.append(refresh_btn)
        root.append(hbar)

        # ── Scrolled Content ──
        scrolled = Gtk.ScrolledWindow(); scrolled.set_hexpand(True); scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content.set_margin_top(16); content.set_margin_bottom(28)
        content.set_margin_start(24); content.set_margin_end(24)

        # Output Devices section header
        self.dev_header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        dl = Gtk.Label(label="AVAILABLE OUTPUT DEVICES"); dl.set_halign(Gtk.Align.START); dl.add_css_class("section-title")
        self.dev_header_box.append(dl)
        self.dev_count_label = Gtk.Label(label=""); self.dev_count_label.add_css_class("section-count")
        self.dev_header_box.append(self.dev_count_label)
        content.append(self.dev_header_box)

        self.device_list = Gtk.ListBox(); self.device_list.add_css_class("device-list")
        self.device_list.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        self.device_list.connect("selected-rows-changed", self.on_selection_changed)
        content.append(self.device_list)

        # Combine button
        self.combine_btn = Gtk.Button(label="Select 2+ devices to combine")
        self.combine_btn.add_css_class("btn-primary"); self.combine_btn.set_sensitive(False)
        self.combine_btn.set_margin_top(16); self.combine_btn.connect("clicked", self.on_combine_clicked)
        content.append(self.combine_btn)

        # Active Combinations section header
        self.comb_header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        cl = Gtk.Label(label="ACTIVE AUDIO BRIDGES"); cl.set_halign(Gtk.Align.START); cl.add_css_class("section-title")
        self.comb_header_box.append(cl)
        self.comb_count_label = Gtk.Label(label=""); self.comb_count_label.add_css_class("section-count")
        self.comb_header_box.append(self.comb_count_label)
        content.append(self.comb_header_box)

        self.combined_list = Gtk.ListBox(); self.combined_list.add_css_class("combined-list")
        self.combined_list.set_selection_mode(Gtk.SelectionMode.NONE)
        content.append(self.combined_list)

        scrolled.set_child(content); root.append(scrolled); self.set_child(root)
        self.refresh_data(None)

    # ── Selection ──
    def on_selection_changed(self, listbox):
        count = len(listbox.get_selected_rows())
        if count >= 2:
            self.combine_btn.set_label(f"⚡ Combine {count} Selected Devices")
            self.combine_btn.set_sensitive(True)
        else:
            self.combine_btn.set_label("Select 2+ devices to combine")
            self.combine_btn.set_sensitive(False)

    def on_combine_clicked(self, button):
        rows = self.device_list.get_selected_rows()
        if len(rows) < 2: return
        button.set_label("Creating Bridge…"); button.set_sensitive(False)
        PulseAudioManager.create_combined([r.sink_name for r in rows])
        self.refresh_data(None)

    # ── Refresh ──
    def refresh_data(self, _btn):
        for lst in (self.device_list, self.combined_list):
            while lst.get_first_child(): lst.remove(lst.get_first_child())

        sinks = PulseAudioManager.get_sinks()
        modules = PulseAudioManager.get_combined_modules()
        default = PulseAudioManager.get_default_sink()

        self.dev_count_label.set_text(f"{len(sinks)}")
        for s in sinks: self.device_list.append(self._hw_row(s, default))

        self.comb_count_label.set_text(f"{len(modules)}")
        if not modules:
            row = Gtk.ListBoxRow(); row.set_selectable(False)
            lbl = Gtk.Label(label="No active combined bridges"); lbl.add_css_class("empty-state")
            row.set_child(lbl); self.combined_list.append(row)
        else:
            for m in modules: self.combined_list.append(self._comb_row(m, default, sinks))
        self.on_selection_changed(self.device_list)

    def _get_device_icon(self, sink):
        desc = (sink.get('description', '') + ' ' + sink.get('name', '')).lower()
        if 'bluez' in desc or 'bluetooth' in desc: return "🎧"
        elif 'headphone' in desc or 'headset' in desc: return "🎧"
        elif 'hdmi' in desc or 'displayport' in desc: return "🖥️"
        elif 'combined' in desc: return "⚡"
        else: return "🔊"

    # ── Hardware Row ──
    def _hw_row(self, sink, default):
        row = Gtk.ListBoxRow(); row.sink_name = sink['name']; row.add_css_class("device-row")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        
        # Icon
        icon_lbl = Gtk.Label(label=self._get_device_icon(sink)); icon_lbl.add_css_class("device-icon")
        icon_lbl.set_valign(Gtk.Align.CENTER); top.append(icon_lbl)

        # Status dot
        dot = Gtk.Box(); dot.add_css_class("status-dot")
        dot.add_css_class("active" if sink.get('state') == 'RUNNING' else "inactive")
        dot.set_valign(Gtk.Align.CENTER); top.append(dot)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); info.set_hexpand(True)
        n = Gtk.Label(label=sink.get('description', sink['name'])); n.set_halign(Gtk.Align.START); n.add_css_class("device-name")
        info.append(n)
        i = Gtk.Label(label=sink['name']); i.set_halign(Gtk.Align.START); i.add_css_class("device-id"); i.set_ellipsize(3)
        info.append(i); top.append(info)

        if sink['name'] == default:
            b = Gtk.Label(label="DEFAULT"); b.add_css_class("badge-default"); b.set_valign(Gtk.Align.CENTER); top.append(b)
        else:
            btn = Gtk.Button(label="Set Default"); btn.add_css_class("btn-ghost"); btn.set_valign(Gtk.Align.CENTER)
            btn.connect("clicked", lambda b, n=sink['name']: self.on_set_default(n)); top.append(btn)
        outer.append(top)

        # Volume bar
        vol_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        vol_row.add_css_class("hw-volume-row"); vol_row.set_margin_start(34)
        adj = Gtk.Adjustment(value=sink.get('volume', 100), lower=0, upper=100, step_increment=1, page_increment=10, page_size=0)
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
        scale.set_draw_value(False); scale.add_css_class("volume-slider"); scale.set_hexpand(True)
        vlbl = Gtk.Label(label=f"{sink.get('volume', 100)}%"); vlbl.add_css_class("volume-value-label")
        scale.connect("value-changed", self._on_hw_vol, sink['name'], vlbl)
        vol_row.append(scale); vol_row.append(vlbl); outer.append(vol_row)

        row.set_child(outer); return row

    def _on_hw_vol(self, scale, name, lbl):
        v = int(scale.get_value()); lbl.set_text(f"{v}%")
        PulseAudioManager.set_sink_volume_async(name, v)

    # ── Combined Row ──
    def _comb_row(self, mod, default, sinks):
        row = Gtk.ListBoxRow(); row.add_css_class("device-row"); row.set_selectable(False)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); card.add_css_class("combined-card-inner")

        sink_name = mod.get('arguments', {}).get('sink_name', 'combined')
        slaves_str = mod.get('arguments', {}).get('slaves', '')
        slave_names = [s.strip() for s in slaves_str.split(',') if s.strip()]

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        icon_lbl = Gtk.Label(label="⚡"); icon_lbl.add_css_class("device-icon"); icon_lbl.set_valign(Gtk.Align.CENTER)
        hdr.append(icon_lbl)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); info.set_hexpand(True)

        desc = f"Combined Bridge Output"
        for s in sinks:
            if s['name'] == sink_name: desc = s.get('description', desc); break
        n = Gtk.Label(label=desc); n.set_halign(Gtk.Align.START); n.add_css_class("device-name"); info.append(n)
        i = Gtk.Label(label=sink_name); i.set_halign(Gtk.Align.START); i.add_css_class("device-id"); i.set_ellipsize(3)
        info.append(i); hdr.append(info)

        cb = Gtk.Label(label=f"{len(slave_names)} DEVICES"); cb.add_css_class("badge-combined"); cb.set_valign(Gtk.Align.CENTER)
        hdr.append(cb)

        if sink_name == default:
            b = Gtk.Label(label="DEFAULT"); b.add_css_class("badge-default"); b.set_valign(Gtk.Align.CENTER); hdr.append(b)
        else:
            btn = Gtk.Button(label="Set Default"); btn.add_css_class("btn-accent"); btn.set_valign(Gtk.Align.CENTER)
            btn.connect("clicked", lambda b, n=sink_name: self.on_set_default(n)); hdr.append(btn)

        ubtn = Gtk.Button(label="Remove"); ubtn.add_css_class("btn-danger"); ubtn.set_valign(Gtk.Align.CENTER)
        ubtn.connect("clicked", lambda b, i=mod['id']: self.on_unload(i)); hdr.append(ubtn)
        card.append(hdr)

        # Slave volumes
        if slave_names:
            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); vbox.add_css_class("slaves-volume-box")
            title = Gtk.Label(label="SLAVE DEVICE VOLUMES"); title.set_halign(Gtk.Align.START); title.add_css_class("slaves-section-title")
            vbox.append(title)

            for sn in slave_names:
                ss = next((s for s in sinks if s['name'] == sn), None)
                sd = ss.get('description', sn) if ss else sn
                sv = ss.get('volume', 100) if ss else 100

                sr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); sr.add_css_class("slave-volume-row")
                
                s_icon = Gtk.Label(label=self._get_device_icon({'description': sd, 'name': sn})); s_icon.set_valign(Gtk.Align.CENTER)
                sr.append(s_icon)

                si = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); si.set_hexpand(True)
                sl = Gtk.Label(label=sd); sl.set_halign(Gtk.Align.START); sl.add_css_class("slave-name-label"); sl.set_ellipsize(3); si.append(sl)
                sid = Gtk.Label(label=sn); sid.set_halign(Gtk.Align.START); sid.add_css_class("slave-id-label"); sid.set_ellipsize(3); si.append(sid)
                sr.append(si)

                adj = Gtk.Adjustment(value=sv, lower=0, upper=100, step_increment=1, page_increment=10, page_size=0)
                sc = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
                sc.set_draw_value(False); sc.add_css_class("volume-slider"); sc.set_size_request(140, -1); sc.set_valign(Gtk.Align.CENTER)
                vl = Gtk.Label(label=f"{sv}%"); vl.add_css_class("volume-value-label"); vl.set_valign(Gtk.Align.CENTER)
                sc.connect("value-changed", self._on_slave_vol, sn, vl)
                sr.append(sc); sr.append(vl); vbox.append(sr)
            card.append(vbox)

        row.set_child(card); return row

    def _on_slave_vol(self, scale, name, lbl):
        v = int(scale.get_value()); lbl.set_text(f"{v}%")
        PulseAudioManager.set_sink_volume_async(name, v)

    def on_set_default(self, name):
        PulseAudioManager.set_default(name); self.refresh_data(None)

    def on_unload(self, mid):
        PulseAudioManager.delete_combined(mid); self.refresh_data(None)


class AudioBridgeApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='com.kalki.audiobridge', flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.connect('activate', self.on_activate)

    def on_activate(self, app):
        self.load_css()
        AudioBridgeWindow(application=app).present()

    def load_css(self):
        css = Gtk.CssProvider()
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'style.css')
        if os.path.exists(path):
            css.load_from_path(path)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


if __name__ == '__main__':
    import sys
    sys.exit(AudioBridgeApp().run(sys.argv))
