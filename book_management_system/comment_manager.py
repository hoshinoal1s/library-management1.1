"""
评论管理模块
"""
import streamlit as st
from database import get_db_connection
from auth import UserAuth
import pandas as pd
from datetime import datetime


class CommentManager:
    def __init__(self):
        self.auth = UserAuth()

    def show_book_comments(self, book_id):
        """显示某本书的评论"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                c.id,
                c.content,
                c.rating,
                c.created_at,
                u.real_name,
                u.department
            FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.book_id = ?
            ORDER BY c.created_at DESC
            '''

            comments = pd.read_sql(query, conn, params=(book_id,))

            if comments.empty:
                st.info("📭 暂无评论，快来发表第一条评论吧！")
                return comments

            # 显示评论统计
            total_comments = len(comments)
            avg_rating = comments['rating'].mean() if 'rating' in comments.columns and not comments[
                'rating'].isna().all() else 0

            col1, col2 = st.columns(2)
            with col1:
                st.metric("评论总数", total_comments)
            with col2:
                if avg_rating > 0:
                    st.metric("平均评分", f"{avg_rating:.1f} ⭐")

            # 显示评论列表
            for _, comment in comments.iterrows():
                self._display_comment_card(comment)

            return comments

    def _display_comment_card(self, comment):
        """显示单个评论卡片"""
        with st.container():
            col1, col2 = st.columns([1, 4])

            with col1:
                # 显示评分星星
                if comment['rating']:
                    rating_text = "⭐" * int(comment['rating'])
                    st.markdown(f"**{rating_text}**")

                # 显示评论者信息
                st.markdown(f"**{comment['real_name']}**")
                st.caption(f"{comment['department']}")

            with col2:
                # 显示评论内容
                st.markdown(f"{comment['content']}")

                # 显示评论时间
                comment_time = comment['created_at'][:19] if len(comment['created_at']) > 10 else comment['created_at']
                st.caption(f"📅 {comment_time}")

            st.divider()

    def show_add_comment_form(self, book_id, book_title):
        """显示添加评论表单"""
        user_info = self.auth.get_user_info()
        if not user_info:
            st.warning("请先登录后再发表评论")
            return

        st.subheader("💬 发表评论")

        with st.form("add_comment_form"):
            st.info(f"您正在评论《{book_title}》")

            # 评分
            rating = st.slider(
                "评分",
                min_value=1,
                max_value=5,
                value=5,
                help="1星为最低，5星为最高"
            )

            # 显示星星预览
            stars = "⭐" * rating
            st.markdown(f"**您的评分**: {stars}")

            # 评论内容
            content = st.text_area(
                "评论内容",
                placeholder="请输入您的评论...",
                height=100,
                max_chars=500,
                help="最多500个字符"
            )

            col1, col2 = st.columns(2)
            with col1:
                submit = st.form_submit_button("发表评论", type="primary")
            with col2:
                st.caption(f"剩余字符: {500 - len(content) if content else 500}")

            if submit:
                if not content.strip():
                    st.error("请输入评论内容")
                elif len(content.strip()) < 5:
                    st.error("评论内容太短，请至少输入5个字符")
                else:
                    success, message = self.add_comment(
                        user_info['id'],
                        book_id,
                        content.strip(),
                        rating
                    )

                    if success:
                        st.success(message)
                        st.balloons()
                        st.rerun()
                    else:
                        st.error(message)

    def add_comment(self, user_id, book_id, content, rating=None):
        """添加评论到数据库"""
        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                # 检查是否已经评论过（可选限制）
                cursor.execute('''
                SELECT id FROM comments 
                WHERE user_id = ? AND book_id = ?
                ''', (user_id, book_id))

                existing_comment = cursor.fetchone()

                if existing_comment:
                    return False, "您已经评论过这本书了"

                # 插入新评论
                cursor.execute('''
                INSERT INTO comments 
                (user_id, book_id, content, rating, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (user_id, book_id, content, rating))

                conn.commit()

                # 记录日志
                self.auth.log_action(user_id, 'add_comment', 'book',
                                     f"评论图书ID: {book_id}")

                return True, "评论发表成功！"

            except Exception as e:
                conn.rollback()
                return False, f"发表评论失败: {str(e)}"

    def show_my_comments(self):
        """显示我的评论"""
        user_info = self.auth.get_user_info()
        if not user_info:
            st.error("请先登录")
            return

        st.title("💭 我的评论")

        with get_db_connection() as conn:
            query = '''
            SELECT 
                c.id,
                c.content,
                c.rating,
                c.created_at,
                b.title,
                b.author,
                b.isbn
            FROM comments c
            JOIN books b ON c.book_id = b.id
            WHERE c.user_id = ?
            ORDER BY c.created_at DESC
            '''

            comments = pd.read_sql(query, conn, params=(user_info['id'],))

            if comments.empty:
                st.info("📭 您还没有发表过任何评论")
                return

            # 显示统计
            total = len(comments)
            avg_rating = comments['rating'].mean() if not comments['rating'].isna().all() else 0

            col1, col2 = st.columns(2)
            with col1:
                st.metric("我的评论数", total)
            with col2:
                if avg_rating > 0:
                    st.metric("我的平均评分", f"{avg_rating:.1f} ⭐")

            # 显示评论列表
            for _, comment in comments.iterrows():
                self._display_my_comment_card(comment)

    def _display_my_comment_card(self, comment):
        """显示我的评论卡片"""
        with st.container():
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**《{comment['title']}》**")
                st.markdown(f"作者: {comment['author']} | ISBN: {comment['isbn']}")

                if comment['rating']:
                    rating_text = "⭐" * int(comment['rating'])
                    st.markdown(f"**我的评分**: {rating_text}")

                st.markdown(f"**我的评论**: {comment['content']}")

                comment_time = comment['created_at'][:19] if len(comment['created_at']) > 10 else comment['created_at']
                st.caption(f"📅 评论时间: {comment_time}")

            with col2:
                if st.button("删除", key=f"delete_comment_{comment['id']}", type="secondary"):
                    self.delete_comment(comment['id'], comment['title'])

            st.divider()

    def delete_comment(self, comment_id, book_title):
        """删除评论"""
        user_info = self.auth.get_user_info()

        with get_db_connection() as conn:
            cursor = conn.cursor()

            try:
                # 检查是否有权限删除
                cursor.execute('''
                SELECT user_id FROM comments WHERE id = ?
                ''', (comment_id,))

                comment = cursor.fetchone()

                if not comment:
                    st.error("评论不存在")
                    return

                # 只有评论所有者或管理员可以删除
                if comment['user_id'] != user_info['id'] and not user_info['is_admin']:
                    st.error("您没有权限删除此评论")
                    return

                # 删除评论
                cursor.execute('DELETE FROM comments WHERE id = ?', (comment_id,))
                conn.commit()

                # 记录日志
                self.auth.log_action(user_info['id'], 'delete_comment', 'book',
                                     f"删除评论ID: {comment_id}, 图书: {book_title}")

                st.success(f"✅ 已删除对《{book_title}》的评论")
                time.sleep(1)
                st.rerun()

            except Exception as e:
                conn.rollback()
                st.error(f"删除失败: {str(e)}")

    def show_admin_comment_management(self):
        """显示管理员评论管理"""
        if not self.auth.is_admin():
            st.error("需要管理员权限")
            return

        st.title("📋 评论管理")

        # 搜索和筛选
        col1, col2, col3 = st.columns(3)

        with col1:
            search_term = st.text_input("搜索评论", placeholder="关键词、书名、用户名")

        with col2:
            filter_option = st.selectbox(
                "筛选",
                ["全部评论", "今日评论", "最近一周", "带评分的评论"]
            )

        with col3:
            sort_option = st.selectbox(
                "排序",
                ["最新评论", "最早评论", "最高评分", "最低评分"]
            )

        # 构建查询
        query = '''
        SELECT 
            c.id,
            c.content,
            c.rating,
            c.created_at,
            u.real_name,
            u.username,
            b.title,
            b.author
        FROM comments c
        JOIN users u ON c.user_id = u.id
        JOIN books b ON c.book_id = b.id
        WHERE 1=1
        '''

        params = []

        if search_term:
            query += " AND (c.content LIKE ? OR b.title LIKE ? OR u.real_name LIKE ? OR u.username LIKE ?)"
            search_param = f"%{search_term}%"
            params.extend([search_param, search_param, search_param, search_param])

        if filter_option == "今日评论":
            query += " AND DATE(c.created_at) = DATE('now')"
        elif filter_option == "最近一周":
            query += " AND c.created_at >= datetime('now', '-7 days')"
        elif filter_option == "带评分的评论":
            query += " AND c.rating IS NOT NULL"

        # 排序
        if sort_option == "最新评论":
            query += " ORDER BY c.created_at DESC"
        elif sort_option == "最早评论":
            query += " ORDER BY c.created_at ASC"
        elif sort_option == "最高评分":
            query += " ORDER BY c.rating DESC NULLS LAST"
        elif sort_option == "最低评分":
            query += " ORDER BY c.rating ASC NULLS LAST"

        with get_db_connection() as conn:
            comments = pd.read_sql(query, conn, params=params if params else None)

            if comments.empty:
                st.info("📭 暂无评论")
                return

            # 显示统计
            total = len(comments)
            avg_rating = comments['rating'].mean() if 'rating' in comments.columns and not comments[
                'rating'].isna().all() else 0
            today_count = len(comments[comments['created_at'].str.contains(
                datetime.now().strftime('%Y-%m-%d'))]) if not comments.empty else 0

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("总评论数", total)
            with col2:
                if avg_rating > 0:
                    st.metric("平均评分", f"{avg_rating:.1f}")
            with col3:
                st.metric("今日评论", today_count)

            # 显示评论表格
            st.dataframe(
                comments[['title', 'author', 'real_name', 'rating', 'content', 'created_at']],
                column_config={
                    "title": "书名",
                    "author": "作者",
                    "real_name": "评论者",
                    "rating": "评分",
                    "content": "评论内容",
                    "created_at": "评论时间"
                },
                use_container_width=True,
                hide_index=True
            )

            # 批量操作
            st.subheader("批量操作")
            col1, col2 = st.columns(2)

            with col1:
                if st.button("导出评论数据", type="secondary"):
                    self.export_comments_to_excel(comments)

            with col2:
                if st.button("删除无意义评论", type="secondary"):
                    st.info("开发中...")

    def export_comments_to_excel(self, comments_df):
        """导出评论数据到Excel"""
        try:
            from io import BytesIO
            import pandas as pd

            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                comments_df.to_excel(writer, sheet_name='评论数据', index=False)

            st.download_button(
                label="📥 下载Excel文件",
                data=output.getvalue(),
                file_name=f"评论数据_{datetime.now().strftime('%Y%m%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except Exception as e:
            st.error(f"导出失败: {str(e)}")


# 在文件末尾添加时间模块导入
import time