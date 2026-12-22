import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { buildWsUrl } from '../api/client';
import type { WsEventMessage } from '../types';
import { useAuth } from './AuthContext';

export type WsStatus = 'disconnected' | 'connecting' | 'connected' | 'reconnecting';

type Listener = (msg: WsEventMessage) => void;

interface SocketContextValue {
  status: WsStatus;
  subscribeUserEvents: (listener: Listener) => () => void;
  subscribeSlotChannel: (
    channel: { locationId: string; serviceId: string; date: string; slotPeriod: string },
    listener: Listener
  ) => () => void;
}

const SocketContext = createContext<SocketContextValue | null>(null);

export function SocketProvider({ children }: { children: React.ReactNode }) {
  const { token, user } = useAuth();
  const [status, setStatus] = useState<WsStatus>('disconnected');
  const userListeners = useRef<Set<Listener>>(new Set());
  const retryRef = useRef<number>(0);

  const subscribeUserEvents = useCallback((listener: Listener) => {
    userListeners.current.add(listener);
    return () => {
      userListeners.current.delete(listener);
    };
  }, []);

  useEffect(() => {
    if (!token || !user?.id) {
      setStatus('disconnected');
      return;
    }

    let closed = false;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;

    const connect = () => {
      if (closed) return;
      setStatus(retryRef.current > 0 ? 'reconnecting' : 'connecting');
      const url = buildWsUrl(`/ws/user/${user.id}`, token);
      ws = new WebSocket(url);

      ws.onopen = () => {
        retryRef.current = 0;
        setStatus('connected');
        pingTimer = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) ws.send('ping');
        }, 25000);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data) as WsEventMessage;
          if (msg.event === 'PONG' || msg.event === 'CONNECTED') return;
          userListeners.current.forEach((cb) => cb(msg));
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (pingTimer !== undefined) window.clearInterval(pingTimer);
        if (closed) return;
        setStatus('reconnecting');
        const delay = Math.min(15000, 800 * Math.pow(1.8, retryRef.current)) + Math.random() * 400;
        retryRef.current += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      closed = true;
      if (pingTimer !== undefined) window.clearInterval(pingTimer);
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [token, user?.id]);

  const subscribeSlotChannel = useCallback(
    (
      channel: { locationId: string; serviceId: string; date: string; slotPeriod: string },
      listener: Listener
    ) => {
      if (!token) return () => {};
      let closed = false;
      let ws: WebSocket | null = null;
      let reconnectTimer: number | undefined;
      let attempt = 0;

      const connect = () => {
        if (closed) return;
        const path = `/ws/queue/${channel.locationId}/${channel.serviceId}/${channel.date}/${channel.slotPeriod}`;
        ws = new WebSocket(buildWsUrl(path, token));
        ws.onopen = () => {
          attempt = 0;
        };
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data) as WsEventMessage;
            if (msg.event === 'PONG' || msg.event === 'CONNECTED') return;
            listener(msg);
          } catch {
            // ignore
          }
        };
        ws.onclose = () => {
          if (closed) return;
          const delay = Math.min(15000, 900 * Math.pow(1.8, attempt));
          attempt += 1;
          reconnectTimer = window.setTimeout(connect, delay);
        };
      };

      connect();

      return () => {
        closed = true;
        if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
        ws?.close();
      };
    },
    [token]
  );

  return (
    <SocketContext.Provider value={{ status, subscribeUserEvents, subscribeSlotChannel }}>
      {children}
    </SocketContext.Provider>
  );
}

export function useSocket() {
  const ctx = useContext(SocketContext);
  if (!ctx) throw new Error('useSocket must be used within SocketProvider');
  return ctx;
}
