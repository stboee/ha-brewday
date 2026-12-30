/* Lovelace owns the authenticated connection. Only the dedicated editor protocol
 * crosses the sandbox boundary. No access token is passed into the frame. */
const VERSION = "2026.12.30a1";
if (import.meta.url.split("/").at(-2) !== VERSION) throw new Error("Last inn Templateeditor på nytt.");
const TYPE = "bryggedagsassistent/editor";
const fallback = new Map();
const editorActions = new Set(["list", "open", "sample", "create", "save", "delete"]);

class BrewdayTemplateEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.reconnect = () => {
      this.marked = undefined;
      this.markDraft();
      this.updateFrame(true);
    };
    this.leave = event => {
      if (this.cache) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
  }

  setConfig(config) {
    this.config = config;
    this.updateFrame(true);
  }

  getCardSize() { return 15; }

  set hass(value) {
    const before = this.ha;
    this.ha = value;
    if (value.connection !== before?.connection || value.user?.id !== before?.user?.id) {
      this.unbind();
      if (this.isConnected) this.bind();
    }
    this.updateFrame();
  }

  connectedCallback() {
    if (this.ha && !this.connection) this.bind();
    this.updateFrame();
  }

  disconnectedCallback() {
    this.unbind();
  }

  unbind() {
    this.connection?.removeEventListener?.("ready", this.reconnect);
    window.removeEventListener("beforeunload", this.leave);
    this.connection = null;
    this.port?.close();
    this.port = null;
    this.frame = null;
    this.shadowRoot.replaceChildren();
  }

  bind() {
    if (!this.ha?.user?.id || !this.ha.user.is_admin) return;
    this.connection = this.ha.connection;
    this.connection?.addEventListener?.("ready", this.reconnect);
    window.addEventListener("beforeunload", this.leave);
    this.key = "brewday:editor:1:" + this.ha.user.id;
    this.cache = fallback.get(this.key) || null;
    try { this.cache ||= JSON.parse(sessionStorage.getItem(this.key)); } catch {}
    this.marked = undefined;
    this.markDraft();
  }

  call(op, payload) {
    return this.ha.callWS({type:TYPE, version:VERSION, op, payload});
  }

  markDraft() {
    const dirty = Boolean(this.cache);
    if (this.marked === dirty || !this.ha?.user?.is_admin) return;
    this.marked = dirty;
    this.call("draft", {dirty}).catch(() => {
      this.marked = undefined;
      this.port?.postMessage({warning:"Kunne ikke oppdatere kladdstatus i HA. Kontroller tilkoblingen."});
    });
  }

  keep(data) {
    this.cache = data;
    if (data) fallback.set(this.key, data);
    else fallback.delete(this.key);
    try {
      if (data) sessionStorage.setItem(this.key, JSON.stringify(data));
      else sessionStorage.removeItem(this.key);
    } catch {
      this.port?.postMessage({warning:"Kladden finnes bare på denne siden. Eksporter JSON før du laster på nytt."});
    }
    this.markDraft();
  }

  updateFrame(force = false) {
    if (!this.isConnected || !this.ha || !this.config || !this.ha.user?.is_admin) return;
    const status = this.ha.states[this.config.status]?.state;
    const selected = this.ha.states[this.config.selection]?.state;
    const context = {locked:status !== "idle", status, selected,
      dark:!!this.ha.themes?.darkMode};
    const changed = this.signature !== JSON.stringify(context);
    this.signature = JSON.stringify(context);
    this.context = context;
    if (this.frame) {
      if (changed || force) this.port?.postMessage({context});
      return;
    }
    const frame = this.frame = document.createElement("iframe");
    frame.title = "Brew Day Assistant · Templateeditor";
    frame.setAttribute("sandbox", "allow-scripts allow-downloads");
    frame.style.cssText = "width:100%;height:calc(100dvh - var(--header-height,56px) - 26px);border:0;display:block";
    frame.addEventListener("load", () => {
      if (this.frame !== frame) return;
      this.port?.close();
      const channel = new MessageChannel();
      const port = this.port = channel.port1;
      port.onmessage = async ({data}) => {
        if (this.port !== port || !this.ha?.user?.is_admin) return;
        if (data?.kind === "ready") {
          port.postMessage({init:true, context:this.context, draft:this.cache});
        } else if (data?.kind === "cache") {
          this.keep(data.draft);
        } else if (data?.kind === "request" && editorActions.has(data.op)) {
          try {
            const result = await this.call(data.op, data.payload);
            port.postMessage({id:data.id, result});
          } catch (error) {
            port.postMessage({id:data.id, error:error.message || "Kontroller forbindelsen til Home Assistant."});
          }
        }
      };
      // Sandboxed documents have an opaque origin. Transfer only the private channel.
      frame.contentWindow.postMessage("brewday-editor", "*", [channel.port2]);
    });
    frame.src = new URL("./template-editor.html", import.meta.url).href;
    // Keep the source link in Lovelace, outside the sandbox and available during a brew.
    const source = document.createElement("a");
    const repo = "https://github.com/stboee/ha-brewday";
    source.href = /a\d+$/.test(VERSION) ? repo + "/tree/main" : repo + "/tree/v" + VERSION;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    source.textContent = "Brew Day Assistant " + VERSION + " · Kildekode og lisens (AGPLv3)";
    source.style.cssText = "display:block;text-align:center;line-height:26px;font-size:12px;color:var(--secondary-text-color)";
    this.shadowRoot.replaceChildren(frame, source);
  }
}

if (!customElements.get("brewday-template-editor")) {
  customElements.define("brewday-template-editor", BrewdayTemplateEditor);
}
