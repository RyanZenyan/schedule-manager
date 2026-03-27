import os
from datetime import timedelta

class Config:
    # 基础配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-me')
    
    # SQLite数据库配置
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///data/schedules.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = True  # 开发模式下显示SQL语句
    
    # 图片生成配置
    IMAGE_WIDTH = 800
    IMAGE_HEIGHT = 600
    FONT_PATH = '/app/static/fonts/simhei.ttf'
    
    # 墨水屏尺寸配置（英寸 -> (宽度, 高度) 像素）
    EINK_SCREEN_SIZES = {
        '4.2': (400, 300),   # 4.2英寸墨水屏
        '7.5': (800, 640),   # 7.5英寸墨水屏
        # 未来可以在这里添加更多尺寸，例如：
        # '10.3': (1872, 1404),
        # '13.3': (2200, 1650),
    }
    
    # 周期性设置
    RECURRENCE_TYPES = [
        'none',
        'daily',
        'weekly',
        'monthly',
        'yearly',
        # 自定义间隔型规则
        'interval_days',    # 每 N 天一次，例如每 90 天
        'interval_months',  # 每 N 个月一次，例如每 2 个月
    ]
    EVENT_TYPES = ['general', 'birthday', 'anniversary', 'festival', 'important_work']
    
    # 上传配置
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    UPLOAD_FOLDER = '/app/uploads'
    
    @classmethod
    def init_app(cls, app):
        # 确保必要目录存在
        os.makedirs(os.path.dirname(cls.SQLALCHEMY_DATABASE_URI.replace('sqlite:///', '')), exist_ok=True)
        os.makedirs(os.path.dirname(cls.FONT_PATH), exist_ok=True)
        os.makedirs(cls.UPLOAD_FOLDER, exist_ok=True)
        
        # 开发模式配置
        if app.debug:
            app.logger.setLevel('DEBUG')

class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = True

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_ECHO = False

config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}