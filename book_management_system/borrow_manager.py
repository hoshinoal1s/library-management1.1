"""
借阅管理功能
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from database import get_db_connection
from auth import UserAuth
import time


class BorrowManager:
    def __init__(self):
        self.auth = UserAuth()

    def show_user_borrows(self):
        """显示用户借阅记录"""
        st.title("📖 我的借阅")

        user_info = self.auth.get_user_info()
        if not user_info:
            st.warning("请先登录")
            return

        # 选项卡
        tab1, tab2 = st.tabs(["当前借阅", "借阅历史"])

        with tab1:
            self._show_current_borrows(user_info['id'])

        with tab2:
            self._show_borrow_history(user_info['id'])

    def _show_current_borrows(self, user_id):
        """显示当前借阅"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                br.id,
                b.title,
                b.author,
                b.isbn,
                br.borrow_time,
                br.due_time,
                br.status,
                julianday(br.due_time) - julianday('now') as days_left
            FROM borrow_records br
            JOIN books b ON br.book_id = b.id
            WHERE br.user_id = ? 
                AND br.status IN ('借阅中', '待审核')
            ORDER BY br.due_time
            '''

            df = pd.read_sql(query, conn, params=(user_id,))

            if df.empty:
                st.info("📭 暂无借阅记录")
                return

            # 显示统计信息
            total = len(df)
            overdue = len(df[(df['status'] == '借阅中') & (df['days_left'] < 0)])
            pending = len(df[df['status'] == '待审核'])

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("借阅总数", total)
            with col2:
                if overdue > 0:
                    st.metric("超期数量", overdue, delta_color="inverse")
                else:
                    st.metric("超期数量", 0)
            with col3:
                st.metric("待审核", pending)

            # 显示借阅列表
            st.divider()
            for _, record in df.iterrows():
                with st.container():
                    col1, col2, col3 = st.columns([3, 1, 1])

                    with col1:
                        st.markdown(f"**{record['title']}**")
                        st.markdown(f"作者: {record['author']}")

                        # 格式化时间
                        borrow_date = pd.to_datetime(record['borrow_time']).strftime('%Y-%m-%d')
                        due_date = pd.to_datetime(record['due_time']).strftime('%Y-%m-%d')
                        days_left = int(record['days_left']) if record['days_left'] else 0

                        if record['status'] == '待审核':
                            st.info(f"⏳ 待审核 | 申请时间: {borrow_date}")
                        elif days_left < 0:
                            st.error(f"⚠️ 超期 {abs(days_left)}天 | 应还: {due_date}")
                        elif days_left <= 3:
                            st.warning(f"⏰ 即将到期 ({days_left}天后) | 应还: {due_date}")
                        else:
                            st.success(f"✅ 借阅中 ({days_left}天后到期) | 应还: {due_date}")

                    with col2:
                        if record['status'] == '借阅中':
                            if st.button("还书", key=f"return_{record['id']}", use_container_width=True):
                                self._return_book(record['id'], user_id)

                    with col3:
                        if record['status'] == '待审核':
                            if st.button("取消", key=f"cancel_{record['id']}", use_container_width=True):
                                self._cancel_borrow_request(record['id'], user_id)

                    st.divider()

    def _return_book(self, record_id, user_id):
        """归还图书"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                # 获取借阅记录
                cursor.execute('''
                SELECT book_id FROM borrow_records 
                WHERE id = ? AND user_id = ? AND status = '借阅中'
                ''', (record_id, user_id))

                record = cursor.fetchone()
                if not record:
                    st.error("未找到借阅记录或状态不正确")
                    return

                # 更新借阅记录
                cursor.execute('''
                UPDATE borrow_records 
                SET status = '已归还',
                    return_time = CURRENT_TIMESTAMP
                WHERE id = ?
                ''', (record_id,))

                # 更新图书库存
                cursor.execute('''
                UPDATE books 
                SET available_count = available_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                ''', (record['book_id'],))

                conn.commit()

                # 记录日志
                self.auth.log_action(user_id, 'return_book', 'borrow', f"归还借阅记录ID: {record_id}")

                st.success("✅ 还书成功！")
                time.sleep(1)
                st.rerun()

            except Exception as e:
                conn.rollback()
                st.error(f"❌ 还书失败: {str(e)}")

    def _cancel_borrow_request(self, record_id, user_id):
        """取消借阅申请"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                cursor.execute('''
                UPDATE borrow_records 
                SET status = '已取消'
                WHERE id = ? AND user_id = ? AND status = '待审核'
                ''', (record_id, user_id))

                if cursor.rowcount > 0:
                    conn.commit()

                    # 记录日志
                    self.auth.log_action(user_id, 'cancel_borrow', 'borrow', f"取消借阅申请ID: {record_id}")

                    st.success("✅ 申请已取消")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ 取消失败：记录不存在或状态不正确")

            except Exception as e:
                conn.rollback()
                st.error(f"❌ 取消失败: {str(e)}")

    def _show_borrow_history(self, user_id):
        """显示借阅历史"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                b.title,
                b.author,
                br.borrow_time,
                br.return_time,
                br.status
            FROM borrow_records br
            JOIN books b ON br.book_id = b.id
            WHERE br.user_id = ? 
                AND br.status IN ('已归还', '已取消')
            ORDER BY br.borrow_time DESC
            LIMIT 50
            '''

            df = pd.read_sql(query, conn, params=(user_id,))

            if df.empty:
                st.info("📭 暂无历史借阅记录")
                return

            # 显示历史记录
            st.dataframe(
                df,
                column_config={
                    "title": "书名",
                    "author": "作者",
                    "borrow_time": "借阅时间",
                    "return_time": "归还时间",
                    "status": "状态"
                },
                use_container_width=True
            )

    def show_admin_borrow_management(self):
        """管理员借阅管理"""
        st.title("📋 借阅审批管理")

        if not self.auth.is_admin():
            st.error("❌ 需要管理员权限")
            return

        # 统计卡片
        pending_count = self._get_pending_count()
        overdue_count = self._get_overdue_count()
        borrowing_count = self._get_borrowing_count()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("待审批", pending_count)
        with col2:
            st.metric("超期借阅", overdue_count, delta_color="inverse")
        with col3:
            st.metric("正在借阅", borrowing_count)

        # 审批管理
        st.subheader("待审批申请")
        self._show_pending_approvals()

        st.subheader("超期借阅")
        self._show_overdue_records()

    def _get_pending_count(self):
        """获取待审批数量"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM borrow_records WHERE status = '待审核'")
            return cursor.fetchone()[0]

    def _get_overdue_count(self):
        """获取超期数量"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
            SELECT COUNT(*) FROM borrow_records 
            WHERE status = '借阅中' AND due_time < CURRENT_TIMESTAMP
            ''')
            return cursor.fetchone()[0]

    def _get_borrowing_count(self):
        """获取正在借阅数量"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM borrow_records WHERE status = '借阅中'")
            return cursor.fetchone()[0]

    def _show_pending_approvals(self):
        """显示待审批记录"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                br.id,
                u.real_name,
                u.department,
                b.title,
                b.author,
                b.isbn,
                br.borrow_time
            FROM borrow_records br
            JOIN users u ON br.user_id = u.id
            JOIN books b ON br.book_id = b.id
            WHERE br.status = '待审核'
            ORDER BY br.borrow_time
            '''

            df = pd.read_sql(query, conn)

            if df.empty:
                st.info("📭 暂无待审批记录")
                return

            for _, record in df.iterrows():
                with st.container():
                    col1, col2, col3 = st.columns([3, 1, 1])

                    with col1:
                        st.markdown(f"**{record['title']}**")
                        st.markdown(f"申请者: {record['real_name']} ({record['department']})")
                        st.markdown(f"作者: {record['author']} | ISBN: {record['isbn']}")
                        st.markdown(f"申请时间: {record['borrow_time']}")

                    with col2:
                        if st.button("✅ 批准", key=f"approve_{record['id']}", use_container_width=True):
                            self._approve_borrow(record['id'])

                    with col3:
                        if st.button("❌ 拒绝", key=f"reject_{record['id']}", use_container_width=True):
                            self._reject_borrow(record['id'])

                    st.divider()

    def _approve_borrow(self, record_id):
        """批准借阅"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                # 获取借阅记录
                cursor.execute('''
                SELECT book_id FROM borrow_records WHERE id = ?
                ''', (record_id,))
                record = cursor.fetchone()

                if not record:
                    st.error("记录不存在")
                    return

                # 检查图书库存
                cursor.execute('''
                SELECT available_count FROM books WHERE id = ?
                ''', (record['book_id'],))
                book = cursor.fetchone()

                if not book or book['available_count'] <= 0:
                    st.error("图书库存不足")
                    return

                # 更新借阅记录
                user_info = self.auth.get_user_info()
                cursor.execute('''
                UPDATE borrow_records 
                SET status = '借阅中',
                    admin_approver_id = ?
                WHERE id = ?
                ''', (user_info['id'], record_id))

                # 更新图书库存和借阅统计
                cursor.execute('''
                UPDATE books 
                SET available_count = available_count - 1,
                    monthly_borrow_count = monthly_borrow_count + 1,
                    total_borrow_count = total_borrow_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                ''', (record['book_id'],))

                conn.commit()

                # 记录日志
                self.auth.log_action(user_info['id'], 'approve_borrow', 'borrow', f"批准借阅ID: {record_id}")

                st.success("✅ 借阅已批准")
                time.sleep(1)
                st.rerun()

            except Exception as e:
                conn.rollback()
                st.error(f"❌ 批准失败: {str(e)}")

    def _reject_borrow(self, record_id):
        """拒绝借阅"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                user_info = self.auth.get_user_info()

                cursor.execute('''
                UPDATE borrow_records 
                SET status = '已取消',
                    admin_approver_id = ?
                WHERE id = ?
                ''', (user_info['id'], record_id))

                conn.commit()

                # 记录日志
                self.auth.log_action(user_info['id'], 'reject_borrow', 'borrow', f"拒绝借阅ID: {record_id}")

                st.success("✅ 借阅已拒绝")
                time.sleep(1)
                st.rerun()

            except Exception as e:
                conn.rollback()
                st.error(f"❌ 拒绝失败: {str(e)}")

    def _show_overdue_records(self):
        """显示超期记录"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                br.id,
                u.real_name,
                u.department,
                u.phone,
                b.title,
                b.author,
                br.borrow_time,
                br.due_time,
                julianday('now') - julianday(br.due_time) as overdue_days
            FROM borrow_records br
            JOIN users u ON br.user_id = u.id
            JOIN books b ON br.book_id = b.id
            WHERE br.status = '借阅中' 
                AND br.due_time < CURRENT_TIMESTAMP
            ORDER BY br.due_time
            '''

            df = pd.read_sql(query, conn)

            if df.empty:
                st.info("🎉 暂无超期借阅")
                return

            for _, record in df.iterrows():
                with st.container():
                    col1, col2 = st.columns([4, 1])

                    with col1:
                        st.markdown(f"**{record['title']}**")
                        st.markdown(f"借阅者: {record['real_name']} ({record['department']})")
                        st.markdown(f"电话: {record['phone']}")
                        st.markdown(f"应还日期: {record['due_time']}")
                        st.error(f"⏰ 已超期 {int(record['overdue_days'])} 天")

                    with col2:
                        if st.button("发提醒", key=f"remind_{record['id']}", use_container_width=True):
                            self._send_overdue_reminder(record)

                    st.divider()

    def _send_overdue_reminder(self, record):
        """发送超期提醒"""
        # 这里可以实现发送邮件或短信提醒
        st.info(f"已向 {record['real_name']} 发送超期提醒")