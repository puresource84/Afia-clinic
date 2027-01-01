/** @odoo-module **/
// Afia interactive dental chart (Manhel, 2 Jan 2027: all eleven changes).
// One widget for every role: clinicians chart and plan, reception reads the
// chart, opens a tooth's history and books the visit. What each user may do
// comes from the server (dental_chart_rights), never from the browser.
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { Component, onWillStart, useState } from "@odoo/owl";

const CONDITION_COLORS = {
    healthy: "#ffffff",
    caries: "#ef5350",
    filled: "#42a5f5",
    crown: "#ffb300",
    root_canal: "#ff8a00",
    implant: "#26a69a",
    bridge: "#8d6e63",
    veneer: "#ec407a",
    mobile: "#fdd835",
    fractured: "#ff7043",
    extracted: "#5e35b1",
    missing: "#9e9e9e",
};
// Change 2: colour by status (existing / planned / done).
const STATUS_COLORS = {
    existing: "#9e9e9e",
    planned: "#e53935",
    done: "#1e88e5",
};
const WHOLE_TOOTH = new Set(["healthy", "crown", "implant", "bridge", "extracted", "missing", "root_canal", "mobile"]);
const SYMBOL_ONLY = new Set(["missing", "extracted", "crown", "root_canal", "implant", "bridge"]);

function conditionList() {
    return [
        ["healthy", _t("Healthy")], ["caries", _t("Caries")], ["filled", _t("Filled")],
        ["crown", _t("Crown")], ["root_canal", _t("Root canal")], ["implant", _t("Implant")],
        ["bridge", _t("Bridge")], ["veneer", _t("Veneer")], ["mobile", _t("Mobility")],
        ["fractured", _t("Fractured")], ["extracted", _t("Extracted")], ["missing", _t("Missing")],
    ];
}
function statusList() {
    return [["existing", _t("Existing")], ["planned", _t("Planned")], ["done", _t("Done")]];
}

// FDI layouts. Adult: upper right→left then left; lower mirrors.
const UPPER = ["18", "17", "16", "15", "14", "13", "12", "11",
               "21", "22", "23", "24", "25", "26", "27", "28"];
const LOWER = ["48", "47", "46", "45", "44", "43", "42", "41",
               "31", "32", "33", "34", "35", "36", "37", "38"];
const UPPER_DECID = ["55", "54", "53", "52", "51", "61", "62", "63", "64", "65"];
const LOWER_DECID = ["85", "84", "83", "82", "81", "71", "72", "73", "74", "75"];
const QUADRANT_DIGITS = { q1: ["1", "5"], q2: ["2", "6"], q3: ["3", "7"], q4: ["4", "8"] };

const OUTLINE_PATHS = {
    molar: "M9,4 C13,2 23,2 27,4 C33,7 34,13 34,18 C34,23 33,29 27,32 " +
           "C23,34 13,34 9,32 C3,29 2,23 2,18 C2,13 3,7 9,4 Z",
    premolar: "M14,3 C16,2 20,2 22,3 C26,5 27,10 27,18 C27,26 26,31 22,33 " +
              "C20,34 16,34 14,33 C10,31 9,26 9,18 C9,10 10,5 14,3 Z",
    canine: "M18,2 C21,2 23,5 24,9 C26,14 27,20 27,24 C27,30 23,34 18,34 " +
            "C13,34 9,30 9,24 C9,20 10,14 12,9 C13,5 15,2 18,2 Z",
    incisor: "M6,16 C6,12 10,9 18,9 C26,9 30,12 30,16 C30,17.5 30,18.5 30,20 " +
             "C30,24 26,27 18,27 C10,27 6,24 6,20 C6,18.5 6,17.5 6,16 Z",
};
const REGION_KEYS = ["top", "right", "bottom", "left", "center"];

export class OdontogramField extends Component {
    static template = "dental_charting.Odontogram";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.ui = useState({
            mode: "adult",          // adult | child | mixed (change 10)
            colorBy: "status",      // status | condition (change 2)
            filter: "all",          // all | existing | planned | done
            active: null,           // tooth whose panel is open (change 3)
            selected: [],           // teeth the next finding applies to (change 7)
            surfaces: [],           // surface codes for the next finding
            condition: "caries",
            status: "existing",
            treatmentId: "",
            note: "",
            saving: false,
            panel: null,
            asOf: "",               // change 9: chart on a past date
            pastData: null,
            showEntry: false,
        });
        this.rights = { can_chart: false, can_notes: false, can_plan: false };
        this.quickButtons = [];
        this.treatments = [];
        onWillStart(async () => {
            const resId = this.props.record.resId;
            if (!resId) {
                return;
            }
            this.rights = await this.orm.call("res.partner", "dental_chart_rights", [[resId]]);
            if (this.rights.can_chart) {
                this.quickButtons = await this.orm.searchRead("dental.chart.quick.button", [],
                    ["name", "condition", "status", "treatment_id", "surface_mesial",
                     "surface_occlusal", "surface_distal", "surface_buccal", "surface_lingual"]);
                this.treatments = await this.orm.searchRead("dental.treatment", [], ["name", "cost"], { limit: 300 });
            }
        });
    }

    // ── Reference data ──────────────────────────────────────────────────
    get conditions() {
        return conditionList().map(([code, label]) => ({ code, label }));
    }
    get statuses() {
        return statusList().map(([code, label]) => ({ code, label }));
    }
    conditionLabel(code) {
        const found = conditionList().find(([c]) => c === code);
        return found ? found[1] : _t("Healthy");
    }
    statusLabel(code) {
        const found = statusList().find(([c]) => c === code);
        return found ? found[1] : "";
    }
    statusColor(code) {
        return STATUS_COLORS[code] || "#9e9e9e";
    }
    get canEdit() {
        return Boolean(this.rights.can_chart) && !this.ui.asOf;
    }

    // ── Layout ──────────────────────────────────────────────────────────
    setMode(mode) {
        this.ui.mode = mode;
        this.closePanel();
    }
    toothType(fdi) {
        const quadrant = fdi[0];
        const position = fdi[1];
        const deciduous = ["5", "6", "7", "8"].includes(quadrant);
        if (["1", "2"].includes(position)) {
            return "incisor";
        }
        if (position === "3") {
            return "canine";
        }
        if (deciduous) {
            return "molar";
        }
        return ["4", "5"].includes(position) ? "premolar" : "molar";
    }
    toothName(fdi) {
        const quadrantNames = {
            1: _t("upper right"), 2: _t("upper left"), 3: _t("lower left"), 4: _t("lower right"),
            5: _t("upper right"), 6: _t("upper left"), 7: _t("lower left"), 8: _t("lower right"),
        };
        const deciduous = Number(fdi[0]) >= 5;
        const adultNames = ["", _t("central incisor"), _t("lateral incisor"), _t("canine"),
            _t("first premolar"), _t("second premolar"), _t("first molar"), _t("second molar"),
            _t("third molar")];
        const childNames = ["", _t("central incisor"), _t("lateral incisor"), _t("canine"),
            _t("first molar"), _t("second molar")];
        const names = deciduous ? childNames : adultNames;
        const label = _t("%(side)s %(tooth)s", { side: quadrantNames[fdi[0]], tooth: names[Number(fdi[1])] || "" });
        return deciduous ? `${label} (${_t("baby tooth")})` : label;
    }
    outlinePath(type) {
        return OUTLINE_PATHS[type] || OUTLINE_PATHS.molar;
    }
    archOf(fdi) {
        return ["1", "2", "5", "6"].includes(fdi[0]) ? "upper" : "lower";
    }
    _place(arr, arch, rx, ry, scale) {
        const cx = 150, cy = 170;
        return arr.map((fdi, i) => {
            const step = 150 / Math.max(arr.length - 1, 1);
            const angle = arch === "upper" ? 195 + step * i : 165 - step * i;
            const rad = (angle * Math.PI) / 180;
            return {
                fdi, arch, scale,
                type: this.toothType(fdi),
                x: cx + rx * Math.cos(rad),
                y: cy + ry * Math.sin(rad),
            };
        });
    }
    get ringTeeth() {
        if (this.ui.mode === "child") {
            return [...this._place(UPPER_DECID, "upper", 110, 140, 1),
                    ...this._place(LOWER_DECID, "lower", 110, 140, 1)];
        }
        const adult = [...this._place(UPPER, "upper", 110, 140, 1),
                       ...this._place(LOWER, "lower", 110, 140, 1)];
        if (this.ui.mode === "mixed") {
            // Change 10: baby teeth on an inner arch, drawn smaller.
            return [...adult,
                    ...this._place(UPPER_DECID, "upper", 58, 80, 0.72),
                    ...this._place(LOWER_DECID, "lower", 58, 80, 0.72)];
        }
        return adult;
    }
    toothTransform(rt) {
        const half = 18 * rt.scale;
        return `translate(${rt.x - half},${rt.y - half}) scale(${rt.scale})`;
    }
    get visibleTeeth() {
        return this.ringTeeth.map((rt) => rt.fdi);
    }

    // ── Chart data ──────────────────────────────────────────────────────
    get chartData() {
        if (this.ui.asOf && this.ui.pastData) {
            return this.ui.pastData;
        }
        return this.props.record.data[this.props.name] || {};
    }
    findingsOf(fdi) {
        const raw = this.chartData[fdi];
        if (!raw) {
            return [];
        }
        if (typeof raw === "string") {
            return [{ condition: raw, status: "existing", surfaces: [], whole: true, id: 0 }];
        }
        if (raw.findings) {
            return raw.findings;
        }
        const surfaces = raw.surfaces || [];
        return [{ condition: raw.condition, status: "existing", surfaces, whole: !surfaces.length, id: 0 }];
    }
    visibleFindings(fdi) {
        const all = this.findingsOf(fdi);
        return this.ui.filter === "all" ? all : all.filter((f) => f.status === this.ui.filter);
    }
    findingColor(f) {
        return this.ui.colorBy === "status"
            ? STATUS_COLORS[f.status] || "#ffffff"
            : CONDITION_COLORS[f.condition] || "#ffffff";
    }
    regionKeys(fdi, arch) {
        const quadrant = fdi[0];
        const mesialRight = ["1", "4", "5", "8"].includes(quadrant);
        const buccalTop = arch === "upper";
        return {
            top: buccalTop ? "B" : "L",
            bottom: buccalTop ? "L" : "B",
            right: mesialRight ? "M" : "D",
            left: mesialRight ? "D" : "M",
            center: "O",
        };
    }
    toothRegions(fdi, arch) {
        const keys = this.regionKeys(fdi, arch);
        // Symbol-only findings (missing, crown...) are drawn as symbols, so
        // the surfaces stay readable underneath.
        const findings = this.visibleFindings(fdi).filter(
            (f) => f.condition !== "healthy" && !SYMBOL_ONLY.has(f.condition));
        const regions = {};
        for (const k of REGION_KEYS) {
            let color = "#ffffff";
            for (const f of findings) {
                if (f.whole || f.surfaces.includes(keys[k])) {
                    color = this.findingColor(f);
                }
            }
            regions[k] = color;
        }
        return regions;
    }
    // Change 8: symbols as well as colours, so colour is never the only
    // signal (and extracted and missing look different).
    toothSymbols(fdi) {
        const out = [];
        for (const f of this.visibleFindings(fdi)) {
            if (!SYMBOL_ONLY.has(f.condition)) {
                continue;
            }
            const color = this.ui.colorBy === "status" ? STATUS_COLORS[f.status] : CONDITION_COLORS[f.condition];
            out.push({
                kind: f.condition,
                color,
                dash: f.status === "planned" ? "3,2" : "none",
                key: `${f.id}-${f.condition}`,
            });
        }
        return out;
    }
    toothTitle(fdi) {
        const items = this.findingsOf(fdi).map((f) =>
            `${this.conditionLabel(f.condition)}${f.surfaces.length ? ` [${f.surfaces.join("")}]` : ""} (${this.statusLabel(f.status)})`);
        return items.length ? `${fdi}: ${items.join(", ")}` : fdi;
    }
    get legendEntries() {
        if (this.ui.colorBy === "status") {
            return statusList().map(([code, label]) => ({ code, label, color: STATUS_COLORS[code] }));
        }
        return conditionList().filter(([code]) => code !== "healthy")
            .map(([code, label]) => ({ code, label, color: CONDITION_COLORS[code] }));
    }

    // ── Selection (changes 3 and 7) ─────────────────────────────────────
    isSelected(fdi) {
        return this.ui.selected.includes(fdi);
    }
    async onToothClick(ev, fdi) {
        if (ev.shiftKey || ev.ctrlKey || ev.metaKey) {
            const sel = new Set(this.ui.selected);
            if (sel.has(fdi)) {
                sel.delete(fdi);
            } else {
                sel.add(fdi);
            }
            this.ui.selected = [...sel];
            if (!this.ui.active) {
                await this.openPanel(fdi, true);
            }
            return;
        }
        if (this.ui.active === fdi) {
            this.closePanel();
            return;
        }
        this.ui.selected = [fdi];
        await this.openPanel(fdi, true);
    }
    selectGroup(key) {
        const visible = this.visibleTeeth;
        let teeth;
        if (key === "upper") {
            teeth = visible.filter((t) => this.archOf(t) === "upper");
        } else if (key === "lower") {
            teeth = visible.filter((t) => this.archOf(t) === "lower");
        } else {
            teeth = visible.filter((t) => (QUADRANT_DIGITS[key] || []).includes(t[0]));
        }
        this.ui.selected = teeth;
        if (!this.ui.active && teeth.length) {
            this.openPanel(teeth[0], true);
        }
        this.ui.showEntry = true;
    }
    async openPanel(fdi, keepSelection = false) {
        this.ui.active = fdi;
        if (!keepSelection) {
            this.ui.selected = [fdi];
        }
        this.ui.surfaces = [];
        const resId = this.props.record.resId;
        this.ui.panel = resId
            ? await this.orm.call("res.partner", "dental_tooth_panel", [[resId], fdi])
            : null;
    }
    closePanel() {
        this.ui.active = null;
        this.ui.panel = null;
        this.ui.selected = [];
        this.ui.surfaces = [];
        this.ui.showEntry = false;
    }
    get activeType() {
        return this.ui.active ? this.toothType(this.ui.active) : null;
    }
    get activeArch() {
        return this.ui.active ? this.archOf(this.ui.active) : null;
    }
    get currentFindings() {
        return this.ui.panel ? this.ui.panel.history.filter((h) => h.current) : [];
    }
    get pastFindings() {
        return this.ui.panel ? this.ui.panel.history.filter((h) => !h.current) : [];
    }
    // Surface picker on the enlarged tooth: surface codes, so the same
    // surfaces apply to every selected tooth.
    get pickerRegions() {
        const keys = this.regionKeys(this.ui.active, this.activeArch);
        const color = this.ui.colorBy === "status" ? STATUS_COLORS[this.ui.status] : CONDITION_COLORS[this.ui.condition];
        const out = {};
        for (const k of REGION_KEYS) {
            out[k] = this.ui.surfaces.includes(keys[k]) ? color : "#ffffff";
        }
        return out;
    }
    toggleSurface(regionKey) {
        if (!this.ui.active) {
            return;
        }
        const code = this.regionKeys(this.ui.active, this.activeArch)[regionKey];
        const set = new Set(this.ui.surfaces);
        if (set.has(code)) {
            set.delete(code);
        } else {
            set.add(code);
        }
        this.ui.surfaces = [...set];
    }
    get surfaceLabel() {
        if (WHOLE_TOOTH.has(this.ui.condition) || !this.ui.surfaces.length) {
            return _t("Whole tooth");
        }
        return ["M", "O", "D", "B", "L"].filter((c) => this.ui.surfaces.includes(c)).join("");
    }
    get selectedLabel() {
        return this.ui.selected.join(", ");
    }

    // ── Saving ──────────────────────────────────────────────────────────
    _linkVals() {
        const ctx = this.props.record.context || {};
        const vals = {};
        if (ctx.default_appointment_id) {
            vals.appointment_id = ctx.default_appointment_id;
        }
        if (ctx.default_doctor_id) {
            vals.doctor_id = ctx.default_doctor_id;
        }
        return vals;
    }
    _findingVals(fdi, { condition, status, surfaces, treatmentId, note }) {
        const whole = WHOLE_TOOTH.has(condition);
        const has = (c) => !whole && surfaces.includes(c);
        const vals = {
            patient_id: this.props.record.resId,
            tooth_fdi: fdi,
            condition,
            status,
            surface_mesial: has("M"),
            surface_occlusal: has("O"),
            surface_distal: has("D"),
            surface_buccal: has("B"),
            surface_lingual: has("L"),
            ...this._linkVals(),
        };
        if (treatmentId) {
            vals.treatment_id = treatmentId;
        }
        if (note) {
            vals.notes = note;
        }
        return vals;
    }
    async _afterSave() {
        await this.props.record.load();
        if (this.ui.active) {
            await this.openPanel(this.ui.active, true);
        }
    }
    async saveFinding() {
        if (!this.canEdit || !this.ui.selected.length) {
            return;
        }
        this.ui.saving = true;
        try {
            const entry = {
                condition: this.ui.condition, status: this.ui.status, surfaces: this.ui.surfaces,
                treatmentId: Number(this.ui.treatmentId) || false, note: this.ui.note,
            };
            await this.orm.create("dental.tooth.record",
                this.ui.selected.map((fdi) => this._findingVals(fdi, entry)));
            this.ui.note = "";
            this.ui.showEntry = false;
            await this._afterSave();
        } finally {
            this.ui.saving = false;
        }
    }
    // Change 6: one click applies a quick button to the selected teeth.
    async applyQuick(button) {
        if (!this.canEdit) {
            return;
        }
        if (!this.ui.selected.length) {
            this.notification.add(_t("Click a tooth first, then the quick button."), { type: "warning" });
            return;
        }
        const surfaces = [["M", "surface_mesial"], ["O", "surface_occlusal"], ["D", "surface_distal"],
            ["B", "surface_buccal"], ["L", "surface_lingual"]].filter(([, f]) => button[f]).map(([c]) => c);
        const entry = {
            condition: button.condition, status: button.status, surfaces,
            treatmentId: button.treatment_id ? button.treatment_id[0] : false, note: "",
        };
        if (button.status === "planned" && this.rights.can_plan) {
            await this.orm.call("res.partner", "dental_add_to_plan",
                [[this.props.record.resId], this.ui.selected, entry.condition, entry.surfaces, entry.treatmentId]);
        } else {
            await this.orm.create("dental.tooth.record",
                this.ui.selected.map((fdi) => this._findingVals(fdi, entry)));
        }
        this.notification.add(_t("%(name)s saved for the selected teeth.", { name: button.name }), { type: "success" });
        await this._afterSave();
    }
    // Change 5: plan the selected teeth straight from the chart.
    async addToPlan() {
        if (!this.canEdit || !this.rights.can_plan || !this.ui.selected.length) {
            return;
        }
        this.ui.saving = true;
        try {
            await this.orm.call("res.partner", "dental_add_to_plan",
                [[this.props.record.resId], this.ui.selected, this.ui.condition, this.ui.surfaces,
                 Number(this.ui.treatmentId) || false]);
            this.notification.add(_t("Added to the treatment plan."), { type: "success" });
            this.ui.showEntry = false;
            await this._afterSave();
        } finally {
            this.ui.saving = false;
        }
    }
    async markDone(findingId) {
        if (!this.canEdit) {
            return;
        }
        await this.orm.call("dental.tooth.record", "action_mark_done", [[findingId]]);
        await this._afterSave();
    }
    async bookVisit() {
        const action = await this.orm.call("res.partner", "action_dental_book_visit", [[this.props.record.resId]]);
        await this.action.doAction(action);
    }
    setFilter(f) {
        this.ui.filter = f;
    }
    setStatus(s) {
        this.ui.status = s;
    }
    hideEntry() {
        this.ui.showEntry = false;
    }
    startEntry() {
        this.ui.showEntry = true;
        if (this.ui.active && !this.ui.selected.length) {
            this.ui.selected = [this.ui.active];
        }
    }
    imageUrl(id) {
        return `/web/image/${id}?width=160`;
    }
    contentUrl(id) {
        return `/web/content/${id}`;
    }

    // ── Change 9: chart on a past date ──────────────────────────────────
    async onAsOfChange(ev) {
        const value = ev.target.value;
        if (!value) {
            this.showToday();
            return;
        }
        this.ui.asOf = value;
        this.ui.pastData = await this.orm.call("res.partner", "dental_chart_on",
            [[this.props.record.resId], value]);
        this.ui.showEntry = false;
    }
    showToday() {
        this.ui.asOf = "";
        this.ui.pastData = null;
    }
}

export const odontogramField = {
    component: OdontogramField,
    supportedTypes: ["json"],
};

registry.category("fields").add("odontogram", odontogramField);
