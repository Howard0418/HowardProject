/**
 * IMS WebSocket Client (/ws/v1/stream) with 30s heartbeat & exponential backoff reconnect.
 */

export type WsEventPayload = {
  type: string;
  [key: string]: unknown;
};

export type WsStatus = "CONNECTING" | "CONNECTED" | "DISCONNECTED";

export interface WsClientOptions {
  url?: string;
  channels?: string[];
  onMessage: (event: WsEventPayload) => void;
  onStatusChange?: (status: WsStatus) => void;
  onReconnect?: () => void;
}

export class ImsWebSocketClient {
  private ws: WebSocket | null = null;
  private closedManually = false;
  private retryAttempt = 0;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private hasConnectedOnce = false;
  private readonly options: WsClientOptions;

  constructor(options: WsClientOptions) {
    this.options = options;
  }

  connect(): void {
    this.closedManually = false;
    this.openSocket();
  }

  disconnect(): void {
    this.closedManually = true;
    this.clearTimers();
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.options.onStatusChange?.("DISCONNECTED");
  }

  private resolveUrl(): string {
    if (this.options.url) return this.options.url;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}/ws/v1/stream`;
  }

  private openSocket(): void {
    if (typeof WebSocket === "undefined") return;
    this.options.onStatusChange?.("CONNECTING");
    const ws = new WebSocket(this.resolveUrl());
    this.ws = ws;

    ws.onopen = () => {
      const wasReconnect = this.hasConnectedOnce;
      this.hasConnectedOnce = true;
      this.retryAttempt = 0;
      this.options.onStatusChange?.("CONNECTED");
      if (this.options.channels?.length) {
        ws.send(JSON.stringify({ type: "subscribe", channels: this.options.channels }));
      }
      this.startHeartbeat();
      if (wasReconnect) {
        this.options.onReconnect?.();
      }
    };

    ws.onmessage = (evt) => {
      try {
        const payload = JSON.parse(String(evt.data)) as WsEventPayload;
        this.options.onMessage(payload);
      } catch {
        // Ignore malformed frame safely
      }
    };

    ws.onclose = () => {
      this.clearTimers();
      this.options.onStatusChange?.("DISCONNECTED");
      if (!this.closedManually) {
        const delayMs = Math.min(30000, 1000 * 2 ** this.retryAttempt);
        this.retryAttempt += 1;
        this.reconnectTimer = setTimeout(() => this.openSocket(), delayMs);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  }

  private startHeartbeat(): void {
    this.clearTimers();
    this.heartbeatTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: "ping" }));
      }
    }, 30000);
  }

  private clearTimers(): void {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }
}
