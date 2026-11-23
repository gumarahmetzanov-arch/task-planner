// WebSocket-клиент с автоматическим переподключением
export function connectWS(token, onEvent) {
  let ws, closed = false, timer;
  const open = () => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws?token=${token}`);
    ws.onmessage = (e) => onEvent(JSON.parse(e.data));
    ws.onclose = (e) => {
      if (!closed && e.code !== 4401) timer = setTimeout(open, 2000);
    };
  };
  open();
  return () => {
    closed = true;
    clearTimeout(timer);
    ws && ws.close();
  };
}
