"""
用户个人中心模块
"""
import streamlit as st
from auth import UserAuth
from database import get_db_connection


class UserProfile:
    def __init__(self):
        self.auth = UserAuth()

    def show_profile(self):
        """显示个人中心"""
        st.title("👤 个人中心")

        user_info = self.auth.get_user_info()
        if not user_info:
            st.error("请先登录")
            return

        # 显示用户信息
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("个人信息")
            st.markdown(f"**用户名**: {user_info['username']}")
            st.markdown(f"**真实姓名**: {user_info['real_name']}")
            st.markdown(f"**部门**: {user_info['department']}")

            if user_info.get('is_admin'):
                st.success("👑 管理员权限")

        with col2:
            st.subheader("账户状态")
            # 获取更多用户信息
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                SELECT phone, union_position, created_at, last_login 
                FROM users WHERE id = ?
                ''', (user_info['id'],))
                user_details = cursor.fetchone()

                if user_details:
                    st.markdown(f"**手机号**: {user_details['phone']}")
                    st.markdown(f"**工会职务**: {user_details['union_position'] or '无'}")
                    st.markdown(f"**注册时间**: {user_details['created_at']}")
                    st.markdown(f"**最后登录**: {user_details['last_login'] or '从未登录'}")

        # 选项卡：修改密码、借阅历史、系统设置
        tab1, tab2, tab3 = st.tabs(["修改密码", "我的借阅历史", "系统设置"])

        with tab1:
            self.show_change_password()

        with tab2:
            self.show_borrow_history(user_info['id'])

        with tab3:
            if user_info['is_admin']:
                self.show_admin_settings()
            else:
                st.info("系统设置功能仅限管理员使用")

    def show_change_password(self):
        """显示修改密码表单"""
        st.subheader("🔐 修改密码")

        user_info = self.auth.get_user_info()

        with st.form("change_password_form"):
            old_password = st.text_input("原密码", type="password",
                                         help="请输入当前使用的密码")
            new_password = st.text_input("新密码", type="password",
                                         help="密码长度至少6位")
            confirm_password = st.text_input("确认新密码", type="password")

            # 密码强度提示
            if new_password:
                if len(new_password) < 6:
                    st.warning("⚠️ 密码长度至少6位")
                elif len(new_password) >= 8:
                    st.success("✅ 密码强度：强")

            submit = st.form_submit_button("修改密码")

            if submit:
                if not all([old_password, new_password, confirm_password]):
                    st.error("请填写所有字段")
                elif new_password != confirm_password:
                    st.error("两次输入的新密码不一致")
                elif len(new_password) < 6:
                    st.error("密码长度至少6位")
                elif old_password == new_password:
                    st.error("新密码不能与原密码相同")
                else:
                    success, message = self.auth.change_password(
                        user_info['id'],
                        old_password,
                        new_password
                    )
                    if success:
                        st.success(message)
                        st.info("出于安全考虑，请重新登录")

                        # 延迟后重新登录
                        import time
                        time.sleep(2)

                        # 退出登录
                        self.auth.logout()
                        st.rerun()
                    else:
                        st.error(message)

    def show_borrow_history(self, user_id):
        """显示用户的借阅历史"""
        st.subheader("📖 借阅历史")

        with get_db_connection() as conn:
            query = '''
            SELECT 
                b.title,
                b.author,
                br.borrow_time,
                br.return_time,
                br.status,
                CASE 
                    WHEN br.status = '已归还' THEN '已完成'
                    WHEN br.status = '借阅中' THEN '进行中'
                    WHEN br.status = '超期' THEN '超期'
                    ELSE '其他'
                END as status_display
            FROM borrow_records br
            JOIN books b ON br.book_id = b.id
            WHERE br.user_id = ?
            ORDER BY br.borrow_time DESC
            LIMIT 50
            '''

            import pandas as pd
            df = pd.read_sql(query, conn, params=(user_id,))

            if df.empty:
                st.info("📭 暂无借阅记录")
                return

            # 统计信息
            total = len(df)
            returned = len(df[df['status'] == '已归还'])
            borrowing = len(df[df['status'] == '借阅中'])

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("总借阅数", total)
            with col2:
                st.metric("已归还", returned)
            with col3:
                st.metric("借阅中", borrowing)

            # 显示表格
            st.dataframe(
                df[['title', 'author', 'borrow_time', 'return_time', 'status_display']],
                column_config={
                    "title": "书名",
                    "author": "作者",
                    "borrow_time": "借阅时间",
                    "return_time": "归还时间",
                    "status_display": "状态"
                },
                use_container_width=True,
                hide_index=True
            )

    def show_admin_settings(self):
        """显示管理员设置"""
        st.subheader("⚙️ 管理员设置")

        # 1. 重置管理员密码（强制重置）
        with st.expander("🔧 重置管理员密码", expanded=False):
            st.warning("此功能用于紧急情况下的密码重置")

            with st.form("admin_reset_form"):
                target_username = st.text_input("要重置的用户名", value="admin")
                new_password = st.text_input("新密码", type="password")
                confirm_password = st.text_input("确认新密码", type="password")

                submit_reset = st.form_submit_button("强制重置密码")

                if submit_reset:
                    if not new_password or not confirm_password:
                        st.error("请输入新密码")
                    elif new_password != confirm_password:
                        st.error("两次输入的密码不一致")
                    elif len(new_password) < 6:
                        st.error("密码长度至少6位")
                    else:
                        success, message = self.reset_user_password(target_username, new_password)
                        if success:
                            st.success(message)
                        else:
                            st.error(message)

        # 2. 用户管理
        with st.expander("👥 用户管理", expanded=False):
            self.show_user_management()

        # 3. 系统维护
        with st.expander("🛠️ 系统维护", expanded=False):
            self.show_system_maintenance()

    def reset_user_password(self, username, new_password):
        """管理员重置用户密码"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 检查用户是否存在
            cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()

            if not user:
                return False, f"用户 '{username}' 不存在"

            # 更新密码
            new_hash = self.auth.hash_password(new_password)
            cursor.execute('''
            UPDATE users SET password_hash = ? WHERE username = ?
            ''', (new_hash, username))

            conn.commit()

            # 记录日志
            admin_info = self.auth.get_user_info()
            self.auth.log_action(
                admin_info['id'],
                'admin_reset_password',
                'auth',
                f"管理员重置用户 {username} 的密码"
            )

            return True, f"✅ 用户 '{username}' 的密码已重置"

    def show_user_management(self):
        """显示用户管理"""
        with get_db_connection() as conn:
            import pandas as pd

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
                return

            # 搜索功能
            search_term = st.text_input("搜索用户", placeholder="用户名、姓名、部门")

            if search_term:
                mask = (df['username'].str.contains(search_term, case=False) |
                        df['real_name'].str.contains(search_term, case=False) |
                        df['department'].str.contains(search_term, case=False))
                filtered_df = df[mask]
            else:
                filtered_df = df

            st.dataframe(
                filtered_df[['username', 'real_name', 'department', 'phone', 'is_admin', 'is_active']],
                column_config={
                    "username": "用户名",
                    "real_name": "真实姓名",
                    "department": "部门",
                    "phone": "手机号",
                    "is_admin": st.column_config.CheckboxColumn("管理员"),
                    "is_active": st.column_config.CheckboxColumn("启用")
                },
                use_container_width=True
            )

    def show_system_maintenance(self):
        """显示系统维护功能"""
        st.info("系统维护功能")

        col1, col2 = st.columns(2)

        with col1:
            if st.button("🔄 重新初始化数据库", type="secondary"):
                from database import init_database
                with st.spinner("正在重新初始化数据库..."):
                    init_database()
                st.success("数据库重新初始化完成")
                st.rerun()

        with col2:
            if st.button("🗑️ 清空测试数据", type="secondary"):
                self.clear_test_data()

    def clear_test_data(self):
        """清空测试数据"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 保留管理员账户，删除其他测试数据
            cursor.execute("DELETE FROM borrow_records")
            cursor.execute("DELETE FROM comments")
            cursor.execute("DELETE FROM books WHERE id > 5")  # 保留前5本示例图书

            conn.commit()
            st.success("测试数据已清空")