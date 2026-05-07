import os
from datetime import datetime

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
API = f"{API_BASE}/api/v1"


st.set_page_config(page_title="ML Credit Service", page_icon=":zap:", layout="wide")


def _login(email: str, password: str) -> dict | None:
    try:
        resp = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=10)
    except requests.RequestException as exc:
        st.error(f"Сервис недоступен: {exc}")
        return None
    if resp.status_code != 200:
        st.error(f"Ошибка входа: {resp.json().get('detail', resp.text)}")
        return None
    return resp.json()


def _api_get(path: str, token: str, params: dict | None = None) -> dict | list | None:
    try:
        resp = requests.get(
            f"{API}{path}",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=15,
        )
    except requests.RequestException as exc:
        st.error(f"Сетевая ошибка: {exc}")
        return None
    if resp.status_code == 401:
        st.session_state.pop("auth", None)
        st.warning("Сессия истекла, войдите заново")
        st.rerun()
    if resp.status_code >= 400:
        st.error(f"{path} -> {resp.status_code}: {resp.text}")
        return None
    return resp.json()


def login_view() -> None:
    st.title("ML Credit Service — личный кабинет")
    with st.form("login"):
        email = st.text_input("Email", value="admin@mlservice.io")
        password = st.text_input("Пароль", type="password", value="admin12345")
        submitted = st.form_submit_button("Войти")
    if submitted:
        tokens = _login(email, password)
        if tokens:
            me = requests.get(
                f"{API}/users/me",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
                timeout=10,
            ).json()
            st.session_state["auth"] = {"tokens": tokens, "user": me}
            st.rerun()


def overview(auth: dict) -> None:
    user = auth["user"]
    token = auth["tokens"]["access_token"]
    col1, col2, col3 = st.columns(3)
    col1.metric("Баланс", f"{float(user['balance']):.2f} кр.")
    col2.metric("Роль", user["role"])
    col3.metric("Email", user["email"])

    st.divider()
    st.subheader("Транзакции")
    txns = _api_get("/billing/transactions", token, params={"limit": 100}) or []
    if txns:
        df = pd.DataFrame(txns)
        df["created_at"] = pd.to_datetime(df["created_at"])
        df["amount"] = df["amount"].astype(float)
        st.dataframe(df[["created_at", "kind", "amount", "balance_after", "description"]], use_container_width=True)
        chart = px.line(df.sort_values("created_at"), x="created_at", y="balance_after", title="Баланс во времени")
        st.plotly_chart(chart, use_container_width=True)
    else:
        st.info("Транзакций пока нет")

    st.subheader("Предсказания")
    preds = _api_get("/ml/predictions", token, params={"limit": 100}) or []
    if preds:
        dfp = pd.DataFrame(preds)
        dfp["created_at"] = pd.to_datetime(dfp["created_at"])
        st.dataframe(
            dfp[["created_at", "status", "cost", "duration_ms", "error_message"]],
            use_container_width=True,
        )
        status_counts = dfp["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        st.plotly_chart(
            px.pie(status_counts, names="status", values="count", title="Статусы предсказаний"),
            use_container_width=True,
        )
    else:
        st.info("Предсказаний пока нет")


def admin_panel(auth: dict) -> None:
    token = auth["tokens"]["access_token"]
    stats = _api_get("/admin/stats", token)
    if stats:
        st.subheader("Сводка по сервису")
        cols = st.columns(4)
        cols[0].metric("Пользователей", stats["users_total"])
        cols[1].metric("Активных", stats["active_users"])
        cols[2].metric("Предсказаний", stats["predictions_total"])
        cols[3].metric("Кредитов потрачено", f"{stats['credits_spent']:.0f}")

        cols = st.columns(2)
        cols[0].metric("Завершено успешно", stats["predictions_completed"])
        cols[1].metric("Ошибок", stats["predictions_failed"])

    st.divider()
    st.subheader("Пользователи")
    users = _api_get("/admin/users", token, params={"limit": 200}) or []
    if users:
        dfu = pd.DataFrame(users)
        dfu["created_at"] = pd.to_datetime(dfu["created_at"])
        dfu["balance"] = dfu["balance"].astype(float)
        st.dataframe(
            dfu[["email", "role", "is_active", "balance", "created_at"]],
            use_container_width=True,
        )


def make_prediction(auth: dict) -> None:
    token = auth["tokens"]["access_token"]
    models = _api_get("/ml/models", token) or []
    if not models:
        st.warning("Активных моделей нет. Обратитесь к администратору.")
        return
    by_slug = {m["slug"]: m for m in models}
    slug = st.selectbox(
        "Модель",
        list(by_slug.keys()),
        format_func=lambda s: f"{by_slug[s]['display_name']} ({by_slug[s]['cost_per_call']} кр.)",
    )
    model = by_slug[slug]

    if model["model_type"] == "linear":
        raw = st.text_input(
            "Признаки (через запятую)",
            value="0.1, -0.4, 0.2, 1.1, 0.0, -0.7, 0.3, 0.5",
        )
        payload = {"features": [float(x.strip()) for x in raw.split(",") if x.strip()]}
    else:
        prompt = st.text_area("Prompt", value="Расскажи, как работает биллинг в ML-сервисе?")
        payload = {"prompt": prompt}

    if st.button("Запустить"):
        resp = requests.post(
            f"{API}/ml/predictions",
            headers={"Authorization": f"Bearer {token}"},
            json={"model_slug": slug, "payload": payload},
            timeout=15,
        )
        if resp.status_code >= 400:
            st.error(resp.json().get("detail", resp.text))
        else:
            st.success(f"Заявка создана: {resp.json()['id']}")
            st.json(resp.json())


def main() -> None:
    st.sidebar.title("Навигация")
    if "auth" not in st.session_state:
        login_view()
        return

    auth = st.session_state["auth"]
    st.sidebar.markdown(f"**{auth['user']['email']}**\nроль: `{auth['user']['role']}`")
    if st.sidebar.button("Выйти"):
        st.session_state.pop("auth", None)
        st.rerun()

    page_options = ["Обзор", "Запустить предсказание"]
    if auth["user"]["role"] == "admin":
        page_options.append("Админ-панель")
    page = st.sidebar.radio("Раздел", page_options)

    st.sidebar.caption(f"API: {API_BASE}")
    st.sidebar.caption(f"Обновлено: {datetime.now().strftime('%H:%M:%S')}")

    st.title("ML Credit Service")
    if page == "Обзор":
        overview(auth)
    elif page == "Запустить предсказание":
        make_prediction(auth)
    else:
        admin_panel(auth)


if __name__ == "__main__":
    main()
