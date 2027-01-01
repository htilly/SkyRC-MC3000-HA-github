/* MC3000 page in the sidebar: the views of the dashboard card plus the
 * reports table, without a dashboard to set up. */
import "./mc3000-card.js";
import { t as tr, setLanguage, locale } from "./mc3000-i18n.js?v=2.0.0";

const TABS = [
  ["overzicht", "mdi:battery-charging-high", "tab.overview"],
  ["cellen", "mdi:database-outline", "tab.cells"],
  ["programmas", "mdi:format-list-checks", "tab.programs"],
  ["rapporten", "mdi:table-large", "tab.reports"],
];
const CSS = `
:host { display:flex; flex-direction:column; height:100vh; height:100dvh; background:var(--primary-background-color); color:var(--primary-text-color); }
header { display:flex; align-items:center; gap:4px; min-height:var(--header-height,56px); padding:env(safe-area-inset-top) 8px 0; box-sizing:border-box;
  background:var(--app-header-background-color,var(--primary-color)); color:var(--app-header-text-color,#fff); border-bottom:var(--app-header-border-bottom,none); }
nav { display:flex; flex:1; overflow-x:auto; align-self:stretch; }
button { display:flex; align-items:center; gap:8px; padding:0 14px; background:none; border:0; border-bottom:2px solid transparent; color:inherit; font:inherit; font-size:14px; cursor:pointer; opacity:.75; white-space:nowrap; }
button[aria-selected=true] { border-bottom-color:currentColor; opacity:1; }
button:focus-visible { outline:2px solid currentColor; outline-offset:-4px; }
main { flex:1; overflow:auto; min-height:0; }
.page { max-width:960px; margin:0 auto; padding:16px; box-sizing:border-box; }
iframe { display:block; width:100%; height:100%; border:0; }
@media (max-width:600px) { button span { display:none; } .page { padding:8px; } button { flex:1; justify-content:center; } }
`;

class Mc3000Panel extends HTMLElement {
  set hass(hass) {
    this._hass = hass;
    const changed = setLanguage(hass.locale?.language || hass.language);
    if (!this.shadowRoot) this._init();
    else if (changed) this._labels();
    this._menu.hass = hass;
    if (this._card) this._card.hass = hass;
  }
  set narrow(narrow) { this._narrow = narrow; if (this._menu) this._menu.narrow = narrow; }
  set route(route) { this._route = route; if (this.shadowRoot) this._show(); }

  _init() {
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${CSS}</style><header><ha-menu-button></ha-menu-button><nav role="tablist">${TABS.map(([key, icon]) =>
      `<button role="tab" data-view="${key}"><ha-icon icon="${icon}"></ha-icon><span></span></button>`).join("")}</nav></header><main></main>`;
    this._menu = root.querySelector("ha-menu-button");
    this._menu.narrow = this._narrow;
    this._main = root.querySelector("main");
    root.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      history.pushState(null, "", `${this._route?.prefix || "/mc3000"}/${b.dataset.view}`);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    }));
    this._labels();
    this._show();
  }
  _labels() {
    for (const [key, , label] of TABS) {
      const b = this.shadowRoot.querySelector(`[data-view="${key}"]`);
      b.querySelector("span").textContent = tr(label);
      b.setAttribute("aria-label", tr(label));
    }
  }
  _show() {
    const path = (this._route?.path || "").split("/")[1];
    const view = TABS.some(([key]) => key === path) ? path : "overzicht";
    if (view === this._view) return;
    this._view = view;
    this.shadowRoot.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.view === view)));
    this._card = null;
    if (view === "rapporten") {
      const frame = document.createElement("iframe");
      frame.src = `/local/mc3000/rapporten-live.html?lang=${locale().slice(0, 2)}`;
      frame.title = tr("tab.reports");
      this._main.replaceChildren(frame);
      return;
    }
    const page = document.createElement("div");
    page.className = "page";
    this._card = document.createElement("mc3000-card");
    this._card.setConfig({ view });
    this._card.hass = this._hass;
    page.append(this._card);
    this._main.replaceChildren(page);
  }
}
if (!customElements.get("mc3000-panel")) customElements.define("mc3000-panel", Mc3000Panel);
