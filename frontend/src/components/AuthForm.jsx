import React, { useState } from "react";
import { useStore } from "../store.jsx";

export default function AuthForm() {
  const { login, register } = useStore();
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      if (mode === "login") await login(f.email, f.password);
      else await register(f.name, f.email, f.password);
    } catch (e2) { setErr(e2.message); }
  };

  return (
    <form className="auth" onSubmit={submit}>
      <h2>{mode === "login" ? "Вход" : "Регистрация"}</h2>
      {mode === "register" && <input placeholder="Имя" value={f.name} onChange={set("name")} required />}
      <input type="email" placeholder="Email" value={f.email} onChange={set("email")} required />
      <input type="password" placeholder="Пароль (не менее 6 символов)" minLength={6} value={f.password} onChange={set("password")} required />
      <button className="primary">{mode === "login" ? "Войти" : "Зарегистрироваться"}</button>
      <button type="button" onClick={() => setMode(mode === "login" ? "register" : "login")}>
        {mode === "login" ? "Нет аккаунта? Регистрация" : "Уже есть аккаунт? Войти"}
      </button>
      {err && <div className="error">{err}</div>}
    </form>
  );
}
