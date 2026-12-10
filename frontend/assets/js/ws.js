/* Meridian CRM — Real-Time WebSockets (Notifications & Team Chat) */
window.Meridian = window.Meridian || {};

Meridian.ws = (function () {
  let notifSocket = null;
  let chatSocket = null;
  let reconnectTimer = null;

  function wsUrl(path) {
    const proto = window.location.protocol === 'https:' ? 'wss://' : 'ws://';
    return proto + window.location.host + path;
  }

  function connectNotifications(onNotification) {
    if (notifSocket && notifSocket.readyState <= 1) return;
    try {
      notifSocket = new WebSocket(wsUrl('/ws/notifications/'));
      notifSocket.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === 'notification' && onNotification) {
            onNotification(msg.data);
          }
        } catch (_) {}
      };
      notifSocket.onclose = () => {
        clearTimeout(reconnectTimer);
        reconnectTimer = setTimeout(() => connectNotifications(onNotification), 8000);
      };
    } catch (_) {}
  }

  function connectChat(roomId, onMessage) {
    disconnectChat();
    try {
      chatSocket = new WebSocket(wsUrl(`/ws/chat/${roomId}/`));
      chatSocket.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === 'message' && onMessage) onMessage(msg.data);
        } catch (_) {}
      };
    } catch (_) {}
  }

  function sendChat(content) {
    if (chatSocket && chatSocket.readyState === WebSocket.OPEN) {
      chatSocket.send(JSON.stringify({ content }));
      return true;
    }
    return false;
  }

  function disconnectChat() {
    if (chatSocket) {
      try { chatSocket.close(); } catch (_) {}
      chatSocket = null;
    }
  }

  return { connectNotifications, connectChat, sendChat, disconnectChat };
})();
