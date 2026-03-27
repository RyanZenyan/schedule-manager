"""日志工具模块"""
import logging
import json
from functools import wraps
from flask import request, g
from datetime import datetime

def setup_logging(app):
    """设置日志配置"""
    if not app.debug:
        # 生产环境：只记录 INFO 及以上级别
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    else:
        # 开发环境：记录 DEBUG 级别
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

def get_logger(name):
    """获取日志记录器"""
    return logging.getLogger(name)

def log_request_info(app):
    """请求日志中间件"""
    @app.before_request
    def log_request():
        """记录请求信息"""
        g.start_time = datetime.utcnow()
        
        # 获取请求信息
        method = request.method
        path = request.path
        remote_addr = request.remote_addr
        user_agent = request.headers.get('User-Agent', 'Unknown')
        
        # 获取请求参数
        args = dict(request.args)
        # 隐藏敏感信息（user_key 只显示前8位）
        if 'user_key' in args:
            user_key = args['user_key']
            if user_key and len(user_key) > 8:
                args['user_key'] = user_key[:8] + '...'
        
        # 获取请求体（如果是 JSON）
        body = None
        if request.is_json and request.json:
            body = request.json.copy()
            # 隐藏敏感信息
            if 'user_key' in body and body['user_key']:
                user_key = body['user_key']
                if len(user_key) > 8:
                    body['user_key'] = user_key[:8] + '...'
        
        # 记录请求日志
        app.logger.info(
            f"[REQUEST] {method} {path} | "
            f"IP: {remote_addr} | "
            f"Args: {json.dumps(args, ensure_ascii=False)} | "
            f"Body: {json.dumps(body, ensure_ascii=False) if body else 'None'}"
        )
    
    @app.after_request
    def log_response(response):
        """记录响应信息"""
        # 计算处理时间
        if hasattr(g, 'start_time'):
            duration = (datetime.utcnow() - g.start_time).total_seconds()
        else:
            duration = 0
        
        # 获取响应数据（如果是 JSON）
        response_data = None
        if response.is_json:
            try:
                # 注意：这里不能直接读取 response.get_data()，因为会消耗响应流
                # 我们只记录状态码和大小
                pass
            except:
                pass
        
        # 记录响应日志
        app.logger.info(
            f"[RESPONSE] {request.method} {request.path} | "
            f"Status: {response.status_code} | "
            f"Duration: {duration:.3f}s | "
            f"Size: {response.content_length or 0} bytes"
        )
        
        return response

def log_error(app):
    """错误日志处理"""
    @app.errorhandler(Exception)
    def handle_exception(e):
        """记录异常信息"""
        app.logger.error(
            f"[ERROR] {request.method} {request.path} | "
            f"Exception: {type(e).__name__} | "
            f"Message: {str(e)}",
            exc_info=True
        )
        # 让 Flask 的默认错误处理继续
        raise

def log_operation(operation_name):
    """操作日志装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            logger = logging.getLogger(f.__module__)
            
            # 记录操作开始
            logger.info(f"[OPERATION] {operation_name} - Started")
            
            try:
                result = f(*args, **kwargs)
                # 记录操作成功
                logger.info(f"[OPERATION] {operation_name} - Completed successfully")
                return result
            except Exception as e:
                # 记录操作失败
                logger.error(
                    f"[OPERATION] {operation_name} - Failed: {type(e).__name__}: {str(e)}",
                    exc_info=True
                )
                raise
        return decorated_function
    return decorator
