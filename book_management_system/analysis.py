"""
数据分析功能
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from io import BytesIO
from database import get_db_connection


class DataAnalyzer:
    def __init__(self):
        pass

    def show_analysis_dashboard(self):
        """显示数据分析仪表板"""
        st.title("📊 数据分析")

        # 时间范围选择
        col1, col2, col3 = st.columns(3)

        with col1:
            report_type = st.selectbox(
                "报告类型",
                ["月度报告", "季度报告", "年度报告", "自定义范围"]
            )

        start_date = None
        end_date = None

        if report_type == "自定义范围":
            with col2:
                start_date = st.date_input("开始日期", value=datetime.now() - timedelta(days=30))
            with col3:
                end_date = st.date_input("结束日期", value=datetime.now())
        else:
            # 自动设置时间范围
            if report_type == "月度报告":
                start_date = datetime.now().replace(day=1)
                end_date = datetime.now()
            elif report_type == "季度报告":
                current_quarter = (datetime.now().month - 1) // 3 + 1
                start_date = datetime(datetime.now().year, 3 * (current_quarter - 1) + 1, 1)
                end_date = datetime.now()
            else:  # 年度报告
                start_date = datetime(datetime.now().year, 1, 1)
                end_date = datetime.now()

        # 生成报告按钮
        if st.button("生成分析报告", type="primary"):
            with st.spinner("正在生成报告..."):
                analysis = self.generate_analysis(start_date, end_date)
                self.display_analysis_results(analysis)

    def generate_analysis(self, start_date, end_date):
        """生成分析数据"""
        analysis = {}

        # 1. 系统统计
        analysis['system_stats'] = self._get_system_statistics()

        # 2. 借阅趋势
        analysis['borrow_trend'] = self._analyze_borrow_trend(start_date, end_date)

        # 3. 热门图书
        analysis['popular_books'] = self._analyze_popular_books(start_date, end_date)

        # 4. 类别分析
        analysis['category_analysis'] = self._analyze_category_distribution()

        # 5. 用户分析
        analysis['user_analysis'] = self._analyze_user_behavior(start_date, end_date)

        return analysis

    def _get_system_statistics(self):
        """获取系统统计信息"""
        with get_db_connection() as conn:
            stats = {}

            cursor = conn.cursor()

            # 图书统计
            cursor.execute('''
            SELECT 
                COUNT(*) as total_books,
                SUM(total_count) as total_copies,
                SUM(available_count) as available_copies,
                SUM(total_borrow_count) as total_borrows
            FROM books
            ''')
            book_stats = cursor.fetchone()
            stats['books'] = dict(book_stats)

            # 用户统计
            cursor.execute('''
            SELECT 
                COUNT(*) as total_users,
                SUM(CASE WHEN is_admin = 1 THEN 1 ELSE 0 END) as admin_users,
                SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active_users
            FROM users
            ''')
            user_stats = cursor.fetchone()
            stats['users'] = dict(user_stats)

            # 借阅统计
            cursor.execute('''
            SELECT 
                COUNT(*) as total_records,
                SUM(CASE WHEN status = '借阅中' THEN 1 ELSE 0 END) as borrowing_now,
                SUM(CASE WHEN status = '超期' THEN 1 ELSE 0 END) as overdue_now
            FROM borrow_records
            ''')
            borrow_stats = cursor.fetchone()
            stats['borrows'] = dict(borrow_stats)

            return stats

    def _analyze_borrow_trend(self, start_date, end_date):
        """分析借阅趋势"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                DATE(borrow_time) as date,
                COUNT(*) as borrow_count
            FROM borrow_records
            WHERE borrow_time BETWEEN ? AND ?
            GROUP BY DATE(borrow_time)
            ORDER BY date
            '''

            df = pd.read_sql(query, conn, params=(start_date, end_date))

            if df.empty:
                return None

            # 创建趋势图
            fig = px.line(
                df,
                x='date',
                y='borrow_count',
                title='借阅趋势',
                labels={'borrow_count': '借阅次数', 'date': '日期'}
            )

            return {
                'chart': fig,
                'data': df,
                'stats': {
                    'total_borrows': df['borrow_count'].sum(),
                    'avg_daily_borrows': df['borrow_count'].mean(),
                    'max_daily_borrows': df['borrow_count'].max()
                }
            }

    def _analyze_popular_books(self, start_date, end_date):
        """分析热门图书"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                b.title,
                b.author,
                b.category,
                COUNT(br.id) as borrow_count
            FROM books b
            LEFT JOIN borrow_records br ON b.id = br.book_id 
                AND br.borrow_time BETWEEN ? AND ?
            GROUP BY b.id
            HAVING borrow_count > 0
            ORDER BY borrow_count DESC
            LIMIT 10
            '''

            df = pd.read_sql(query, conn, params=(start_date, end_date))

            if df.empty:
                return None

            # 创建柱状图
            fig = px.bar(
                df,
                x='title',
                y='borrow_count',
                color='category',
                title='热门图书TOP10',
                labels={'borrow_count': '借阅次数', 'title': '图书名称'}
            )

            fig.update_layout(xaxis_tickangle=-45)

            return {
                'chart': fig,
                'data': df
            }

    def _analyze_category_distribution(self):
        """分析类别分布"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                category,
                COUNT(*) as book_count,
                SUM(total_count) as total_copies,
                SUM(total_borrow_count) as borrow_count
            FROM books
            GROUP BY category
            ORDER BY book_count DESC
            '''

            df = pd.read_sql(query, conn)

            if df.empty:
                return None

            # 创建饼图
            fig = px.pie(
                df,
                values='book_count',
                names='category',
                title='图书类别分布'
            )

            return {
                'chart': fig,
                'data': df
            }

    def analyze_comments(self, start_date=None, end_date=None):
        """分析评论数据"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                b.category,
                COUNT(c.id) as comment_count,
                AVG(c.rating) as avg_rating,
                COUNT(DISTINCT c.user_id) as user_count
            FROM comments c
            JOIN books b ON c.book_id = b.id
            WHERE 1=1
            '''

            params = []

            if start_date:
                query += " AND c.created_at >= ?"
                params.append(start_date)

            if end_date:
                query += " AND c.created_at <= ?"
                params.append(end_date)

            query += " GROUP BY b.category ORDER BY comment_count DESC"

            df = pd.read_sql(query, conn, params=params if params else None)

            if df.empty:
                return None

            # 创建图表
            fig = px.bar(
                df,
                x='category',
                y='comment_count',
                title='各类别图书评论数量',
                labels={'comment_count': '评论数量', 'category': '图书类别'}
            )

            return {
                'chart': fig,
                'data': df,
                'stats': {
                    'total_comments': df['comment_count'].sum(),
                    'avg_rating': df['avg_rating'].mean(),
                    'active_users': df['user_count'].sum()
                }
            }

    def _analyze_user_behavior(self, start_date, end_date):
        """分析用户行为"""
        with get_db_connection() as conn:
            query = '''
            SELECT 
                u.department,
                COUNT(br.id) as borrow_count,
                COUNT(DISTINCT br.user_id) as user_count
            FROM borrow_records br
            JOIN users u ON br.user_id = u.id
            WHERE br.borrow_time BETWEEN ? AND ?
            GROUP BY u.department
            ORDER BY borrow_count DESC
            '''

            df = pd.read_sql(query, conn, params=(start_date, end_date))

            if df.empty:
                return None

            # 创建柱状图
            fig = px.bar(
                df,
                x='department',
                y='borrow_count',
                title='部门借阅统计',
                labels={'borrow_count': '借阅次数', 'department': '部门'}
            )

            return {
                'chart': fig,
                'data': df
            }

    def display_analysis_results(self, analysis):
        """显示分析结果"""

        # 显示统计卡片
        st.subheader("📈 关键指标")

        stats = analysis.get('system_stats', {})
        book_stats = stats.get('books', {})
        user_stats = stats.get('users', {})
        borrow_stats = stats.get('borrows', {})

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("图书总数", book_stats.get('total_books', 0))

        with col2:
            st.metric("注册用户", user_stats.get('total_users', 0))

        with col3:
            st.metric("累计借阅", book_stats.get('total_borrows', 0))

        with col4:
            st.metric("当前借阅", borrow_stats.get('borrowing_now', 0))

        # 显示借阅趋势
        if analysis.get('borrow_trend', {}).get('chart'):
            st.subheader("📊 借阅趋势")
            st.plotly_chart(analysis['borrow_trend']['chart'], use_container_width=True)

            # 显示趋势统计
            trend_stats = analysis['borrow_trend'].get('stats', {})
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("总借阅量", trend_stats.get('total_borrows', 0))
            with col2:
                st.metric("日均借阅", f"{trend_stats.get('avg_daily_borrows', 0):.1f}")
            with col3:
                st.metric("最高日借阅", trend_stats.get('max_daily_borrows', 0))

        # 显示热门图书
        if analysis.get('popular_books', {}).get('chart'):
            st.subheader("🔥 热门图书")
            st.plotly_chart(analysis['popular_books']['chart'], use_container_width=True)

        # 显示类别分布
        if analysis.get('category_analysis', {}).get('chart'):
            st.subheader("📚 类别分布")
            st.plotly_chart(analysis['category_analysis']['chart'], use_container_width=True)

        # 显示用户分析
        if analysis.get('user_analysis', {}).get('chart'):
            st.subheader("👥 部门借阅分析")
            st.plotly_chart(analysis['user_analysis']['chart'], use_container_width=True)

        # 导出功能
        st.subheader("📥 导出报告")

        if st.button("导出Excel报告"):
            excel_data = self._export_to_excel(analysis)
            st.download_button(
                label="下载Excel报告",
                data=excel_data,
                file_name=f"图书分析报告_{datetime.now().strftime('%Y%m%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

    def _export_to_excel(self, analysis):
        """导出分析数据到Excel"""
        output = BytesIO()

        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # 写入统计摘要
            stats = analysis.get('system_stats', {})

            summary_data = []
            for category, values in stats.items():
                for key, value in values.items():
                    summary_data.append({
                        '分类': category,
                        '指标': key,
                        '数值': value
                    })

            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='统计摘要', index=False)

            # 写入借阅趋势数据
            if analysis.get('borrow_trend', {}).get('data') is not None:
                trend_df = analysis['borrow_trend']['data']
                trend_df.to_excel(writer, sheet_name='借阅趋势', index=False)

            # 写入热门图书数据
            if analysis.get('popular_books', {}).get('data') is not None:
                popular_df = analysis['popular_books']['data']
                popular_df.to_excel(writer, sheet_name='热门图书', index=False)

            # 写入类别分布数据
            if analysis.get('category_analysis', {}).get('data') is not None:
                category_df = analysis['category_analysis']['data']
                category_df.to_excel(writer, sheet_name='类别分布', index=False)

        return output.getvalue()