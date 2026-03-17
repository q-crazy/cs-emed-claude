"""
shared/auth.py — 简单鉴权模块
"""
import streamlit as st

DEV_MODE = False  # 开发模式跳过登录

_ROLE_MAP = {
    "admin": "admin",
    "md1": "reviewer",
    "md2": "reviewer",
    "dm1": "data_manager",
}


def _load_passwords() -> dict:
    """从 secrets.toml 加载密码"""
    try:
        return dict(st.secrets.get("passwords", {}))
    except Exception:
        return {"admin": "admin123", "md1": "md1pass", "md2": "md2pass", "dm1": "dm1pass"}


def require_login():
    """登录门禁：未登录则显示登录界面并 st.stop()"""
    if DEV_MODE:
        st.session_state.setdefault("user", "admin")
        st.session_state.setdefault("role", "admin")
        return

    if st.session_state.get("user"):
        return

    st.markdown("""
    <style>
    .login-container {
        max-width: 400px; margin: 80px auto; padding: 40px;
        background: white; border-radius: 16px;
        box-shadow: 0 4px 24px rgba(0,0,0,0.08);
    }
    </style>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("## 🧬 CSU-eMed")
        st.markdown("##### 慢性荨麻疹临床试验数据审阅平台")
        st.divider()
        username = st.text_input("用户名", key="login_user")
        password = st.text_input("密码", type="password", key="login_pass")
        if st.button("登录", type="primary", use_container_width=True):
            passwords = _load_passwords()
            if username in passwords and passwords[username] == password:
                st.session_state["user"] = username
                st.session_state["role"] = _ROLE_MAP.get(username, "viewer")
                st.rerun()
            else:
                st.error("用户名或密码错误")
        st.caption("默认账号: admin/admin123, md1/md1pass")
    st.stop()


def is_admin() -> bool:
    return st.session_state.get("role") == "admin"


def current_user() -> str:
    return st.session_state.get("user", "anonymous")


def current_role() -> str:
    return st.session_state.get("role", "viewer")


def logout():
    for k in ["user", "role"]:
        st.session_state.pop(k, None)
    st.rerun()
