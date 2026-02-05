"""
图书管理系统 - 主应用程序
集成了系统设置和密码修改功能
"""
import streamlit as st
from streamlit_option_menu import option_menu
import logging
import time

# 导入各个模块
from database import init_database
from auth import UserAuth
from book_manager import BookManager
from borrow_manager import BorrowManager
from analysis import DataAnalyzer
from utils.barcode_tools import show_barcode_scanner

# 配置日志
logging.basicConfig(level=logging.INFO)

# 页面配置
st.set_page_config(
    page_title="图书管理系统",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== 辅助函数 ====================
def reset_user_password_admin(username, new_password):
    """管理员强制重置用户密码"""
    from database import get_db_connection

    with get_db_connection() as conn:
        cursor = conn.cursor()

        # 检查用户是否存在
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()

        if not user:
            return False, f"用户 '{username}' 不存在"

        # 使用auth的哈希方法
        auth = UserAuth()
        new_hash = auth.hash_password(new_password)

        # 更新密码
        cursor.execute('''
        UPDATE users SET password_hash = ? WHERE username = ?
        ''', (new_hash, username))

        conn.commit()

        # 记录日志
        admin_info = auth.get_user_info()
        auth.log_action(
            admin_info['id'] if admin_info else None,
            'admin_reset_password',
            'auth',
            f"重置用户 {username} 的密码"
        )

        return True, f"✅ 用户 '{username}' 的密码已重置"

# ==================== 系统设置相关函数 ====================
def show_account_settings(user_info):
    """显示账户设置"""
    st.subheader("👤 账户设置")

    # 1. 显示当前账户信息
    with st.container():
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**基本信息**")
            st.info(f"**用户名**: {user_info['username']}")
            st.info(f"**真实姓名**: {user_info['real_name']}")
            st.info(f"**部门**: {user_info['department']}")

        with col2:
            st.markdown("**账户状态**")
            from database import get_db_connection
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                SELECT phone, union_position, created_at, last_login, is_admin, is_active
                FROM users WHERE id = ?
                ''', (user_info['id'],))
                account_details = cursor.fetchone()

                if account_details:
                    st.info(f"**手机号**: {account_details['phone']}")
                    st.info(f"**工会职务**: {account_details['union_position'] or '未设置'}")
                    st.info(f"**注册时间**: {account_details['created_at'][:10]}")
                    st.info(f"**最后登录**: {account_details['last_login'][:19] if account_details['last_login'] else '从未登录'}")

                    if account_details['is_admin']:
                        st.success("👑 管理员账户")
                    else:
                        st.info("👤 普通用户")

    st.divider()

    # 2. 修改密码功能
    st.subheader("🔐 修改密码")

    with st.expander("点击修改密码", expanded=True):
        with st.form("change_password_form"):
            st.info("为了账户安全，请定期修改密码")

            old_password = st.text_input("当前密码", type="password",
                                        help="请输入您当前正在使用的密码")
            new_password = st.text_input("新密码", type="password",
                                        help="密码长度至少6位，建议包含字母、数字")
            confirm_password = st.text_input("确认新密码", type="password")

            # 密码强度实时检查
            if new_password:
                strength = "弱"
                color = "red"

                if len(new_password) >= 8:
                    strength = "中"
                    color = "orange"
                if len(new_password) >= 12 and any(c.isdigit() for c in new_password):
                    strength = "强"
                    color = "green"

                progress = min(len(new_password) / 15, 1.0)
                st.progress(progress)
                st.markdown(f"<span style='color:{color};'>密码强度: {strength}</span>",
                           unsafe_allow_html=True)

                if len(new_password) < 6:
                    st.warning("⚠️ 密码长度至少6位")
                elif new_password.isnumeric():
                    st.warning("⚠️ 建议密码包含字母和数字")

            col1, col2 = st.columns([1, 4])
            with col1:
                submit = st.form_submit_button("确认修改", type="primary")
            with col2:
                st.caption("修改密码后需要重新登录")

            if submit:
                auth = UserAuth()

                # 调试：打印输入信息
                print(f"DEBUG - 修改密码尝试:")
                print(f"  用户ID: {user_info['id']}")
                print(f"  用户名: {user_info['username']}")
                print(f"  原密码长度: {len(old_password)}")
                print(f"  新密码长度: {len(new_password)}")

                # 验证输入
                if not all([old_password, new_password, confirm_password]):
                    st.error("❌ 请填写所有字段")
                    print("DEBUG - 错误: 字段不完整")
                elif new_password != confirm_password:
                    st.error("❌ 两次输入的新密码不一致")
                    print("DEBUG - 错误: 密码不一致")
                elif len(new_password) < 6:
                    st.error("❌ 密码长度至少6位")
                    print("DEBUG - 错误: 密码太短")
                elif old_password == new_password:
                    st.error("❌ 新密码不能与原密码相同")
                    print("DEBUG - 错误: 新旧密码相同")
                else:
                    # 修改密码
                    try:
                        success, message = auth.change_password(
                            user_info['id'],
                            old_password,
                            new_password
                        )
                        print(f"DEBUG - change_password 返回: success={success}, message={message}")

                        if success:
                            st.success("✅ " + message)
                            st.balloons()
                            st.info("🔒 出于安全考虑，系统将在5秒后自动退出...")

                            # 倒计时
                            for i in range(5, 0, -1):
                                st.write(f"⏳ {i}秒后退出...")
                                time.sleep(1)

                            auth.logout()
                            st.rerun()
                        else:
                            st.error("❌ " + message)
                            print(f"DEBUG - 密码修改失败: {message}")
                    except Exception as e:
                        st.error(f"❌ 修改密码时发生错误: {str(e)}")
                        print(f"DEBUG - 异常: {str(e)}")
                        import traceback
                        traceback.print_exc()

    st.divider()

    # 3. 个人信息更新
    st.subheader("📝 更新个人信息")
    with st.expander("点击更新个人信息"):
        st.info("如需修改姓名、部门等信息，请联系管理员")

        if st.button("请求修改个人信息"):
            st.info("已发送修改请求给管理员，请等待处理")

def show_preference_settings(user_info):
    """显示系统偏好设置"""
    st.subheader("⚙️ 系统偏好")

    # 1. 界面设置
    with st.container():
        st.markdown("#### 🎨 界面设置")

        theme = st.selectbox(
            "选择主题",
            ["自动", "浅色", "深色"],
            help="选择界面主题颜色"
        )

        language = st.selectbox(
            "选择语言",
            ["中文", "English"],
            index=0
        )

        items_per_page = st.slider(
            "每页显示数量",
            min_value=10,
            max_value=50,
            value=20,
            help="列表页面每页显示的项目数量"
        )

        if st.button("保存界面设置", type="secondary"):
            st.success("界面设置已保存")

    st.divider()

    # 2. 通知设置
    with st.container():
        st.markdown("#### 🔔 通知设置")

        col1, col2 = st.columns(2)

        with col1:
            email_notifications = st.checkbox("邮件通知", value=True)
            borrow_reminder = st.checkbox("借阅到期提醒", value=True)
            system_announcement = st.checkbox("系统公告", value=True)

        with col2:
            sms_notifications = st.checkbox("短信通知", value=False)
            overdue_warning = st.checkbox("超期警告", value=True)
            new_book_notice = st.checkbox("新书上架通知", value=False)

        if st.button("保存通知设置", type="secondary"):
            st.success("通知设置已保存")

    st.divider()

    # 3. 数据设置
    with st.container():
        st.markdown("#### 💾 数据设置")

        if st.button("导出我的数据"):
            from utils.excel_handler import export_users_to_excel
            try:
                excel_data = export_users_to_excel()
                st.download_button(
                    label="📥 下载数据文件",
                    data=excel_data,
                    file_name=f"我的数据_{user_info['username']}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            except Exception as e:
                st.error(f"导出失败: {e}")

        if st.button("清除缓存数据", type="secondary"):
            st.info("缓存已清除")

def show_admin_tools():
    """显示管理员工具"""
    st.subheader("👑 管理员工具")

    # 1. 用户管理
    with st.expander("👥 用户管理", expanded=True):
        from database import get_db_connection
        import pandas as pd

        with get_db_connection() as conn:
            query = '''
            SELECT 
                id,
                username,
                real_name,
                department,
                phone,
                is_admin,
                is_active,
                created_at
            FROM users
            ORDER BY created_at DESC
            '''

            df = pd.read_sql(query, conn)

            if df.empty:
                st.info("暂无用户数据")
            else:
                search_term = st.text_input("🔍 搜索用户",
                                          placeholder="输入用户名、姓名或部门")

                if search_term:
                    mask = (df['username'].str.contains(search_term, case=False) |
                           df['real_name'].str.contains(search_term, case=False) |
                           df['department'].str.contains(search_term, case=False))
                    display_df = df[mask]
                else:
                    display_df = df

                st.dataframe(
                    display_df[['username', 'real_name', 'department', 'phone', 'is_admin', 'is_active']],
                    column_config={
                        "username": "用户名",
                        "real_name": "真实姓名",
                        "department": "部门",
                        "phone": "手机号",
                        "is_admin": st.column_config.CheckboxColumn("管理员", disabled=True),
                        "is_active": st.column_config.CheckboxColumn("启用", disabled=True)
                    },
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**用户操作**")
                col1, col2, col3 = st.columns(3)

                with col1:
                    if st.button("导出用户数据"):
                        from utils.excel_handler import export_users_to_excel
                        excel_data = export_users_to_excel()
                        st.download_button(
                            label="下载Excel",
                            data=excel_data,
                            file_name="用户数据.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )

                with col2:
                    if st.button("重置选中用户密码"):
                        st.info("开发中...")

                with col3:
                    if st.button("禁用选中用户"):
                        st.info("开发中...")

    st.divider()

    # 2. 密码管理工具
    with st.expander("🔑 密码管理", expanded=False):
        st.warning("⚠️ 谨慎操作：此功能允许重置任何用户的密码")

        with st.form("admin_password_reset_form"):
            target_username = st.text_input("目标用户名",
                                          placeholder="输入要重置密码的用户名")
            new_password = st.text_input("新密码", type="password")
            confirm_password = st.text_input("确认新密码", type="password")

            col1, col2 = st.columns(2)
            with col1:
                submit_reset = st.form_submit_button("强制重置密码", type="primary")
            with col2:
                st.caption("⚠️ 此操作无法撤销")

            if submit_reset:
                if not all([target_username, new_password, confirm_password]):
                    st.error("请填写所有字段")
                elif new_password != confirm_password:
                    st.error("两次输入的密码不一致")
                elif len(new_password) < 6:
                    st.error("密码长度至少6位")
                else:
                    success, message = reset_user_password_admin(target_username, new_password)
                    if success:
                        st.success(message)
                    else:
                        st.error(message)

    st.divider()

    # 3. 系统维护
    with st.expander("🛠️ 系统维护", expanded=False):
        st.info("系统维护功能")

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("🔄 重新初始化", type="secondary"):
                from database import init_database
                with st.spinner("正在重新初始化..."):
                    init_database()
                st.success("系统重新初始化完成")
                st.rerun()

        with col2:
            if st.button("📊 生成测试数据", type="secondary"):
                st.info("开发中...")

        with col3:
            if st.button("🗑️ 清理临时文件", type="secondary"):
                st.info("临时文件已清理")

    st.divider()

    # 4. 系统信息
    with st.expander("📊 系统信息", expanded=False):
        import platform
        import sqlite3
        from datetime import datetime

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**系统环境**")
            st.code(f"""
            系统: {platform.system()} {platform.release()}
            Python: {platform.python_version()}
            Streamlit: {st.__version__}
            当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """)

        with col2:
            st.markdown("**数据库信息**")
            try:
                conn = sqlite3.connect('data/library.db')
                cursor = conn.cursor()

                cursor.execute("SELECT COUNT(*) FROM users")
                user_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM books")
                book_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM borrow_records")
                borrow_count = cursor.fetchone()[0]

                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = cursor.fetchall()

                conn.close()

                st.code(f"""
                用户数: {user_count}
                图书数: {book_count}
                借阅记录: {borrow_count}
                数据表: {len(tables)}个
                数据库: library.db
                """)
            except:
                st.error("无法获取数据库信息")

def show_system_settings():
    """显示系统设置页面"""
    st.title("⚙️ 系统设置")

    auth = UserAuth()
    user_info = auth.get_user_info()

    if not user_info:
        st.error("请先登录")
        return

    # 创建选项卡
    tab1, tab2, tab3 = st.tabs(["账户设置", "系统偏好", "管理员工具"])

    with tab1:
        show_account_settings(user_info)

    with tab2:
        show_preference_settings(user_info)

    with tab3:
        if user_info['is_admin']:
            show_admin_tools()
        else:
            st.info("👑 此功能仅限管理员使用")
            st.write("您需要管理员权限才能访问系统管理工具。")

# ==================== 登录和首页函数 ====================
def show_login_page():
    """显示登录页面"""
    st.title("📚 图书管理系统 - 登录")

    # 显示管理员账户提示
    from database import ADMIN_USERNAME, ADMIN_PASSWORD
    st.info(f"""
    **初始管理员账户：**
    - 用户名：`{ADMIN_USERNAME}`
    - 密码：`{ADMIN_PASSWORD}`
    
    💡 首次登录后请在 **系统设置 → 账户设置** 中修改密码
    """)

    auth = UserAuth()

    tab1, tab2 = st.tabs(["登录", "注册"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("用户名")
            password = st.text_input("密码", type="password")
            submit = st.form_submit_button("登录")

            if submit:
                if not username or not password:
                    st.error("请输入用户名和密码")
                else:
                    success, message = auth.login(username, password)
                    if success:
                        st.success(message)

                        # 如果是首次登录admin，提示修改密码
                        if username == ADMIN_USERNAME:
                            st.warning("⚠️ 检测到您使用初始管理员账户登录，请立即修改密码！")

                        st.rerun()
                    else:
                        st.error(message)

    with tab2:
        with st.form("register_form"):
            col1, col2 = st.columns(2)

            with col1:
                username = st.text_input("用户名*")
                real_name = st.text_input("真实姓名*")
                department = st.text_input("部门*")

            with col2:
                password = st.text_input("密码*", type="password")
                phone = st.text_input("手机号*")
                union_position = st.text_input("工会职务")

            submit = st.form_submit_button("注册")

            if submit:
                if not all([username, password, real_name, department, phone]):
                    st.error("请填写所有带*的必填项")
                elif len(password) < 6:
                    st.error("密码长度至少6位")
                else:
                    success, message = auth.register_user(
                        username, password, real_name,
                        department, phone, union_position
                    )
                    if success:
                        st.success(message)
                    else:
                        st.error(message)

def show_home_page(auth):
    """显示首页"""
    st.title(f"🏠 欢迎回来，{auth.get_user_info()['real_name']}！")

    # 快速统计
    from database import get_db_connection
    with get_db_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM books")
        total_books = cursor.fetchone()[0]

        cursor.execute("SELECT SUM(available_count) FROM books")
        available_books = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(*) FROM borrow_records WHERE status IN ('借阅中', '待审核') AND user_id = ?",
                      (auth.get_user_info()['id'],))
        my_borrows = cursor.fetchone()[0]

        if auth.is_admin():
            cursor.execute("SELECT COUNT(*) FROM borrow_records WHERE status = '待审核'")
            pending_approvals = cursor.fetchone()[0]

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("馆藏图书", total_books)
    with col2:
        st.metric("可借图书", available_books)
    with col3:
        st.metric("我的借阅", my_borrows)

    if auth.is_admin():
        col4, col5 = st.columns(2)
        with col4:
            st.metric("待审批", pending_approvals)
        with col5:
            from database import get_db_connection
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM users")
                total_users = cursor.fetchone()[0]
                st.metric("注册用户", total_users)

    st.divider()

    # 快速操作
    st.subheader("🚀 快速操作")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button("📚 浏览图书", use_container_width=True):
            st.session_state.page = "browse"
            st.rerun()

    with col2:
        if st.button("📖 我的借阅", use_container_width=True):
            st.session_state.page = "my_borrow"
            st.rerun()

    with col3:
        if auth.is_admin() and st.button("➕ 添加图书", use_container_width=True):
            st.session_state.page = "add_book"
            st.rerun()

    with col4:
        if auth.is_admin() and st.button("📊 数据分析", use_container_width=True):
            st.session_state.page = "analysis"
            st.rerun()

# ==================== 菜单函数 ====================
def show_admin_menu():
    """显示管理员菜单"""
    menu_items = [
        {"icon": "house", "label": "首页", "key": "home"},
        {"icon": "book", "label": "图书浏览", "key": "browse"},
        {"icon": "bookmark-check", "label": "我的借阅", "key": "my_borrow"},
        {"icon": "chat", "label": "我的评论", "key": "my_comments"},  # 新增
        {"icon": "plus-circle", "label": "添加图书", "key": "add_book"},
        {"icon": "upload", "label": "批量导入", "key": "batch_import"},
        {"icon": "clipboard-check", "label": "借阅审批", "key": "borrow_approval"},
        {"icon": "bar-chart", "label": "数据分析", "key": "analysis"},
        {"icon": "camera", "label": "条码扫描", "key": "barcode"},
        {"icon": "gear", "label": "系统设置", "key": "settings"},
        {"icon": "box-arrow-right", "label": "退出登录", "key": "logout"},
    ]

    return menu_items


def show_user_menu():
    """显示普通用户菜单"""
    menu_items = [
        {"icon": "house", "label": "首页", "key": "home"},
        {"icon": "book", "label": "图书浏览", "key": "browse"},
        {"icon": "bookmark-check", "label": "我的借阅", "key": "my_borrow"},
        {"icon": "chat", "label": "我的评论", "key": "my_comments"},  # 新增
        {"icon": "gear", "label": "系统设置", "key": "settings"},
        {"icon": "box-arrow-right", "label": "退出登录", "key": "logout"},
    ]

    return menu_items

# ==================== 主函数 ====================
def main():
    """主函数"""

    # 初始化数据库
    init_database()

    # 初始化认证
    auth = UserAuth()

    # 检查登录状态
    if not auth.is_authenticated():
        show_login_page()
        return

    # 初始化页面状态
    if 'page' not in st.session_state:
        st.session_state.page = "home"

    # 显示侧边栏
    with st.sidebar:
        st.title("📚 图书管理系统")

        user_info = auth.get_user_info()
        st.markdown(f"### 👤 {user_info['real_name']}")
        st.markdown(f"**部门**: {user_info['department']}")

        if auth.is_admin():
            st.success("👑 管理员")
        else:
            st.info("👤 普通用户")

        st.divider()

        # 显示菜单
        if auth.is_admin():
            menu_items = show_admin_menu()
        else:
            menu_items = show_user_menu()

        selected = option_menu(
            menu_title="导航菜单",
            options=[item["label"] for item in menu_items],
            icons=[item["icon"] for item in menu_items],
            default_index=0,
            key="main_menu"
        )

        # 更新页面状态
        page_map = {item["label"]: item["key"] for item in menu_items}
        st.session_state.page = page_map.get(selected, "home")

        st.divider()

        # 系统信息
        from database import get_db_connection
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM books")
            book_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM users")
            user_count = cursor.fetchone()[0]

        st.markdown("### ℹ️ 系统信息")
        st.caption(f"📚 图书总数: {book_count}")
        st.caption(f"👥 用户总数: {user_count}")
        st.caption(f"🔧 版本: 1.0.0")

        st.divider()
        st.caption("© 2024 图书管理系统")

    # 显示当前页面
    page = st.session_state.page

    if page == "home":
        show_home_page(auth)
    elif page == "browse":
        book_manager = BookManager()
        book_manager.show_book_list()
    elif page == "my_borrow":
        borrow_manager = BorrowManager()
        borrow_manager.show_user_borrows()
    elif page == "add_book":
        book_manager = BookManager()
        book_manager.show_add_book_form()
    elif page == "batch_import":
        book_manager = BookManager()
        book_manager.show_batch_import()
    elif page == "borrow_approval":
        borrow_manager = BorrowManager()
        borrow_manager.show_admin_borrow_management()
    elif page == "analysis":
        analyzer = DataAnalyzer()
        analyzer.show_analysis_dashboard()
    # 在页面路由部分添加
    elif page == "my_comments":
        from comment_manager import CommentManager
        comment_mgr = CommentManager()
        comment_mgr.show_my_comments()
    elif page == "barcode":
        show_barcode_scanner()
    elif page == "settings":
        show_system_settings()
    elif page == "logout":
        auth.logout()
        st.success("已退出登录")
        st.rerun()
    else:
        st.error("页面不存在")
        st.session_state.page = "home"
        st.rerun()

# ==================== 启动应用 ====================
if __name__ == "__main__":
    main()