// Copyright 2026 Cody Zacharias. SPDX-License-Identifier: Apache-2.0
// Dresses GNOME's own Apps Menu extension. It adds no menu of its own, so if this is
// turned off, or a GNOME update changes something, the plain menu is still there.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Pango from 'gi://Pango';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

// Ubuntu's menu is always 132 pixels taller than its categories. This one is only as tall as they are.
const SnugLayout = GObject.registerClass(class HackingLabSnugLayout extends Clutter.BoxLayout {
    vfunc_get_preferred_height(container, forWidth) {
        return container.get_first_child().get_preferred_height(forWidth);
    }
});

function dressCategories(button) {
    for (const row of button.categoriesBox.get_children()) {
        if (row.labIcon)
            continue;
        const gicon = row._category?.get_icon() ?? new Gio.ThemedIcon({name: 'starred-symbolic'});
        row.labIcon = new St.Icon({gicon, icon_size: row._category ? 20 : 14, style_class: row._category ? '' : 'lab-star'});
        row.insert_child_at_index(row.labIcon, 0);
        row.label_actor?.set_y_align(Clutter.ActorAlign.CENTER);
        row.add_style_class_name('lab-category');
    }
}

function markCategory(button, chosen) {
    for (const row of button.categoriesBox.get_children()) {
        if ((row._category?.get_menu_id() ?? null) === (chosen?.get_menu_id() ?? null))
            row.add_style_class_name('lab-chosen');
        else
            row.remove_style_class_name('lab-chosen');
    }
}

function dressApps(button) {
    for (const row of button.applicationsBox.get_children()) {
        const label = row.label_actor;
        if (row.labText || !row._app || !label)
            continue;
        row.labText = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL, x_expand: true, y_align: Clutter.ActorAlign.CENTER,
        });
        row._icon?.set_icon_size?.(26);
        row.remove_child(label);
        label.y_expand = false;     // or a short list spreads out to fill the menu
        label.add_style_class_name('lab-name');
        row.labText.add_child(label);
        const about = row._app.get_description();
        if (about) {
            const line = new St.Label({text: about, style_class: 'lab-about'});
            line.clutter_text.ellipsize = Pango.EllipsizeMode.END;
            row.labText.add_child(line);
        }
        row.add_child(row.labText);
        row.add_style_class_name('lab-app');
    }
}

export default class HackingLabMenu extends Extension {
    enable() {
        // GNOME may start the Apps Menu after this, or restart it, so dress it whenever it turns up
        Main.extensionManager.connectObject('extension-state-changed', () => this._dress(), this);
        this._dress();
    }

    _dress() {
        const button = Main.panel.statusArea['apps-menu'];
        if (!button || button === this._button)
            return;
        this._button = button;
        button.connectObject('destroy', () => (this._button = null), this);
        this._changes = new InjectionManager();
        const after = (name, extra) => this._changes.overrideMethod(button, name, original => function (...args) {
            original.apply(this, args);
            try {
                extra(this, ...args);
            } catch (e) {
                console.warn(`hacking-lab-menu: ${e.message}`);
            }
        });
        after('_displayButtons', dressApps);
        after('selectCategory', markCategory);
        after('_display', b => {
            dressCategories(b);
            markCategory(b, null);
        });
        button.menu.box.add_style_class_name('lab-menu');
        this._layout = button.mainBox.layout_manager;
        button.mainBox.layout_manager = new SnugLayout();
        button._redisplay();
    }

    disable() {
        Main.extensionManager.disconnectObject(this);
        this._changes?.clear();
        this._changes = null;
        if (this._button) {
            this._button.disconnectObject(this);
            this._button.menu.box.remove_style_class_name('lab-menu');
            this._button.mainBox.layout_manager = this._layout;
            this._button._redisplay();
        }
        this._button = null;
        this._layout = null;
    }
}
