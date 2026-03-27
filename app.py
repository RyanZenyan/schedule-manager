from flask import Flask, jsonify
from flask_cors import CORS
import os
import logging
from datetime import datetime
from config import config
from extensions import db
from logger import setup_logging, log_request_info, log_error

def create_app():
    """创建Flask应用"""
    app = Flask(__name__)
    
    # 加载配置
    config_name = os.getenv('FLASK_ENV', 'default')
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    # 设置日志
    setup_logging(app)
    
    # 初始化扩展
    db.init_app(app)
    
    # 本地开发允许所有CORS
    if app.debug:
        CORS(app)
        app.logger.info('CORS enabled for development')
    
    # 注册请求日志中间件
    log_request_info(app)
    log_error(app)
    
    # 注册路由
    register_routes(app)
    
    # 创建数据库表
    with app.app_context():
        create_database(app)
    
    app.logger.info('Application initialized successfully')
    return app

def register_routes(app):
    """注册所有路由"""
    
    # 健康检查端点
    @app.route('/health')
    def health_check():
        """健康检查端点"""
        try:
            # 检查数据库连接
            db.session.execute('SELECT 1')
            return jsonify({
                'status': 'healthy',
                'service': 'schedule-manager',
                'database': 'sqlite',
                'timestamp': datetime.utcnow().isoformat(),
                'version': '1.0.0'
            }), 200
        except Exception as e:
            app.logger.error(f'Health check failed: {e}')
            return jsonify({
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }), 500
    
    # 主页
    @app.route('/')
    def index():
        return jsonify({
            'message': '日程管理系统 API',
            'version': '1.0.0',
            'database': 'SQLite',
            'endpoints': {
                '健康检查': '/health',
                'Web界面': '/web',
                'API文档': '查看Web界面',
                '获取日程': 'GET /api/schedules',
                '创建日程': 'POST /api/schedules',
                '获取图片': 'GET /api/schedules/image',
                '管理日程': 'PUT/DELETE /api/schedules/<id>'
            }
        })
    
    # 导入其他路由
    from routes import init_routes
    init_routes(app)

def create_database(app):
    """创建数据库和表"""
    from models import Schedule, User
    from datetime import datetime, timedelta
    import json
    
    # 创建所有表
    db.create_all()
    
    # 创建超级管理员账号（如果不存在）
    admin_user = User.query.filter_by(is_admin=True).first()
    if not admin_user:
        # 使用固定的管理员user_key，或者从环境变量读取
        admin_key = os.environ.get('ADMIN_USER_KEY', '00000000-0000-0000-0000-000000000000')
        admin_user = User.query.filter_by(user_key=admin_key).first()
        if not admin_user:
            admin_user = User(user_key=admin_key, is_admin=True)
            db.session.add(admin_user)
            db.session.commit()
            app.logger.info(f'Created admin user with key: {admin_key}')
    
    # 如果是空数据库且是开发模式，添加示例数据
    if Schedule.query.count() == 0 and os.getenv('FLASK_ENV') == 'development':
        app.logger.info('Adding sample data to database...')
        
        # 示例数据
        sample_schedules = [
            {
                'title': '团队周会',
                'content': '每周项目进度同步会议',
                'notes': '需要准备上周工作总结',
                'start_time': datetime.now().replace(hour=9, minute=0, second=0) + timedelta(days=1),
                'end_time': datetime.now().replace(hour=10, minute=0, second=0) + timedelta(days=1),
                'recurrence_type': 'weekly',
                'recurrence_data': {'weekdays': [0, 2, 4]},  # 周一、三、五
                'event_type': 'important_work'
            },
            {
                'title': '朋友生日',
                'content': '为朋友庆祝生日',
                'start_time': datetime.now().replace(hour=18, minute=0, second=0) + timedelta(days=3),
                'end_time': datetime.now().replace(hour=22, minute=0, second=0) + timedelta(days=3),
                'event_type': 'birthday'
            },
            {
                'title': '纪念日',
                'content': '结婚纪念日',
                'notes': '准备礼物和晚餐',
                'start_time': datetime.now().replace(month=6, day=15, hour=19, minute=0, second=0),
                'end_time': datetime.now().replace(month=6, day=15, hour=22, minute=0, second=0),
                'recurrence_type': 'yearly',
                'event_type': 'anniversary'
            },
            {
                'title': '每日晨会',
                'content': '15分钟快速同步',
                'start_time': datetime.now().replace(hour=9, minute=30, second=0) + timedelta(days=1),
                'end_time': datetime.now().replace(hour=9, minute=45, second=0) + timedelta(days=1),
                'recurrence_type': 'daily',
                'event_type': 'general'
            }
        ]
        
        for schedule_data in sample_schedules:
            schedule = Schedule(
                user_key=admin_user.user_key,  # 关键：把示例数据归属到管理员
                title=schedule_data['title'],
                content=schedule_data['content'],
                notes=schedule_data.get('notes', ''),
                start_time=schedule_data['start_time'],
                end_time=schedule_data['end_time'],
                recurrence_type=schedule_data.get('recurrence_type', 'none'),
                event_type=schedule_data.get('event_type', 'general')
            )
            
            if 'recurrence_data' in schedule_data:
                schedule.recurrence_data = json.dumps(schedule_data['recurrence_data'])
            
            db.session.add(schedule)
        
        db.session.commit()
        app.logger.info(f'Added {len(sample_schedules)} sample schedules')

# 创建应用实例
app = create_app()

if __name__ == '__main__':
    app.run(
        debug=True, 
        host='0.0.0.0', 
        port=5000,
        use_reloader=True
    )