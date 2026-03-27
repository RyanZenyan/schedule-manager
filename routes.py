from flask import render_template, request, jsonify, send_file, session, current_app
from datetime import datetime, date, timedelta
import json
import io
import logging
from models import Schedule, RecurrenceRule, User
from image_generator import generate_schedule_image
from auth import require_user_key, require_admin, validate_user_key
from extensions import db

logger = logging.getLogger(__name__)

def init_routes(app):
    """初始化路由"""
    
    @app.route('/web')
    def web_index():
        """Web页面主页"""
        return render_template('index.html')
    
    # ========== 用户管理接口 ==========
    
    @app.route('/api/users/login', methods=['POST'])
    def login():
        """用户登录验证"""
        try:
            data = request.json
            user_key = data.get('user_key')
            
            logger.info(f"[LOGIN] Login attempt - user_key: {user_key[:8] + '...' if user_key and len(user_key) > 8 else user_key}")
            
            if not user_key:
                logger.warning("[LOGIN] Login failed - Missing user_key")
                return jsonify({
                    'success': False,
                    'error': 'Missing user_key'
                }), 400
            
            # 验证user_key
            is_valid, user = validate_user_key(user_key)
            if not is_valid:
                logger.warning(f"[LOGIN] Login failed - Invalid user_key: {user_key[:8] + '...' if len(user_key) > 8 else user_key}")
                return jsonify({
                    'success': False,
                    'error': 'Invalid user_key'
                }), 401
            
            logger.info(f"[LOGIN] Login successful - user_id: {user.id}, is_admin: {user.is_admin}")
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'user': user.to_dict()
            })
            
        except Exception as e:
            logger.error(f"[LOGIN] Login error: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/users', methods=['POST'])
    @require_admin
    def create_user(*args, **kwargs):
        """创建新用户（仅管理员）"""
        try:
            current_user = kwargs.get('current_user')
            logger.info(f"[USER_CREATE] Admin user_id={current_user.id} creating new user")
            
            # 生成新的user_key
            new_user_key = User.generate_user_key()
            logger.debug(f"[USER_CREATE] Generated new user_key: {new_user_key[:8]}...")
            
            # 创建用户
            new_user = User(
                user_key=new_user_key,
                is_admin=False
            )
            
            db.session.add(new_user)
            db.session.commit()
            
            logger.info(f"[USER_CREATE] User created successfully - user_id: {new_user.id}, user_key: {new_user_key[:8]}...")
            
            return jsonify({
                'success': True,
                'message': 'User created successfully',
                'user': new_user.to_dict()
            }), 201
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"[USER_CREATE] Failed to create user: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/users', methods=['GET'])
    @require_admin
    def list_users(*args, **kwargs):
        """获取用户列表（仅管理员）"""
        try:
            current_user = kwargs.get('current_user')
            logger.info(f"[USER_LIST] Admin user_id={current_user.id} requesting user list")
            
            users = User.query.all()
            logger.info(f"[USER_LIST] Found {len(users)} users")
            
            return jsonify({
                'success': True,
                'count': len(users),
                'users': [user.to_dict() for user in users]
            })
        except Exception as e:
            logger.error(f"[USER_LIST] Error listing users: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    # ========== 日程管理接口 ==========
    
    @app.route('/api/schedules', methods=['GET'])
    @require_user_key
    def get_schedules(*args, **kwargs):
        """获取某一天的日程列表"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            
            # 获取日期参数（必需）
            date_str = request.args.get('date')
            event_type = request.args.get('event_type')
            
            logger.info(f"[SCHEDULE_GET] user_id={current_user.id}, date={date_str}, event_type={event_type}")
            
            if not date_str:
                logger.warning(f"[SCHEDULE_GET] Missing date parameter for user_id={current_user.id}")
                return jsonify({
                    'success': False,
                    'error': 'Missing date parameter. Format: YYYY-MM-DD'
                }), 400
            
            try:
                target_date = datetime.fromisoformat(date_str).date()
            except ValueError:
                logger.warning(f"[SCHEDULE_GET] Invalid date format: {date_str} for user_id={current_user.id}")
                return jsonify({
                    'success': False,
                    'error': 'Invalid date format. Use YYYY-MM-DD'
                }), 400
            
            # 查询该用户的所有日程
            query = Schedule.query.filter_by(user_key=user_key)
            
            # 可选的事件类型筛选
            if event_type:
                query = query.filter_by(event_type=event_type)
            
            all_schedules = query.all()
            logger.debug(f"[SCHEDULE_GET] Found {len(all_schedules)} base schedules for user_id={current_user.id}")
            
            # 根据重复规则生成该日期的实际日程
            result_schedules = []
            for schedule in all_schedules:
                recurrence_dates = schedule.get_recurrence_dates(target_date, target_date)
                for occurrence_date in recurrence_dates:
                    schedule_dict = schedule.to_dict()
                    schedule_dict['occurrence_date'] = occurrence_date.isoformat()
                    result_schedules.append(schedule_dict)
            
            # 按时间排序
            result_schedules.sort(key=lambda x: x['occurrence_date'])
            
            logger.info(f"[SCHEDULE_GET] Returning {len(result_schedules)} schedules for date={target_date}, user_id={current_user.id}")
            
            return jsonify({
                'success': True,
                'date': target_date.isoformat(),
                'count': len(result_schedules),
                'schedules': result_schedules
            })
            
        except Exception as e:
            logger.error(f"[SCHEDULE_GET] Error: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/schedules', methods=['POST'])
    @require_user_key
    def create_schedule(*args, **kwargs):
        """创建新日程"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            data = request.json
            
            logger.info(f"[SCHEDULE_CREATE] user_id={current_user.id}, title={data.get('title')}, recurrence_type={data.get('recurrence_type', 'none')}")
            
            # 验证必要字段
            required_fields = ['title', 'content', 'start_time', 'end_time']
            for field in required_fields:
                if field not in data:
                    logger.warning(f"[SCHEDULE_CREATE] Missing required field: {field} for user_id={current_user.id}")
                    return jsonify({
                        'success': False,
                        'error': f'Missing required field: {field}'
                    }), 400
            
            # 创建日程对象
            schedule = Schedule(
                user_key=user_key,
                title=data['title'],
                content=data['content'],
                notes=data.get('notes', ''),
                start_time=datetime.fromisoformat(data['start_time']),
                end_time=datetime.fromisoformat(data['end_time']),
                recurrence_type=data.get('recurrence_type', 'none'),
                event_type=data.get('event_type', 'general')
            )
            
            # 处理周期性规则
            if schedule.recurrence_type != 'none' and 'recurrence_data' in data:
                schedule.recurrence_data = json.dumps(data['recurrence_data'])
                logger.debug(f"[SCHEDULE_CREATE] Recurrence data: {data['recurrence_data']}")
            
            # 保存到数据库
            db.session.add(schedule)
            db.session.commit()
            
            logger.info(f"[SCHEDULE_CREATE] Schedule created successfully - schedule_id={schedule.id}, user_id={current_user.id}")
            
            return jsonify({
                'success': True,
                'message': 'Schedule created successfully',
                'schedule': schedule.to_dict()
            }), 201
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"[SCHEDULE_CREATE] Error creating schedule: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/schedules/<int:schedule_id>', methods=['GET'])
    @require_user_key
    def get_schedule(schedule_id, *args, **kwargs):
        """获取单个日程详情"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            
            logger.info(f"[SCHEDULE_GET_ONE] user_id={current_user.id}, schedule_id={schedule_id}")
            
            schedule = Schedule.query.filter_by(id=schedule_id, user_key=user_key).first()
            if not schedule:
                logger.warning(f"[SCHEDULE_GET_ONE] Schedule not found or access denied - schedule_id={schedule_id}, user_id={current_user.id}")
                return jsonify({
                    'success': False,
                    'error': 'Schedule not found or access denied'
                }), 404
            
            logger.info(f"[SCHEDULE_GET_ONE] Schedule retrieved - schedule_id={schedule_id}, title={schedule.title}")
            
            return jsonify({
                'success': True,
                'schedule': schedule.to_dict()
            })
        except Exception as e:
            logger.error(f"[SCHEDULE_GET_ONE] Error: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/schedules/<int:schedule_id>', methods=['PUT'])
    @require_user_key
    def update_schedule(schedule_id, *args, **kwargs):
        """更新日程"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            data = request.json
            
            logger.info(f"[SCHEDULE_UPDATE] user_id={current_user.id}, schedule_id={schedule_id}, fields={list(data.keys()) if data else []}")
            
            schedule = Schedule.query.filter_by(id=schedule_id, user_key=user_key).first()
            if not schedule:
                logger.warning(f"[SCHEDULE_UPDATE] Schedule not found or access denied - schedule_id={schedule_id}, user_id={current_user.id}")
                return jsonify({
                    'success': False,
                    'error': 'Schedule not found or access denied'
                }), 404
            
            # 更新字段
            update_fields = ['title', 'content', 'notes', 'start_time', 'end_time', 
                            'recurrence_type', 'event_type']
            
            updated_fields = []
            for field in update_fields:
                if field in data:
                    if field in ['start_time', 'end_time']:
                        setattr(schedule, field, datetime.fromisoformat(data[field]))
                    else:
                        setattr(schedule, field, data[field])
                    updated_fields.append(field)
            
            # 更新周期性数据
            if 'recurrence_data' in data:
                schedule.recurrence_data = json.dumps(data['recurrence_data'])
                updated_fields.append('recurrence_data')
            
            schedule.updated_at = datetime.utcnow()
            db.session.commit()
            
            logger.info(f"[SCHEDULE_UPDATE] Schedule updated successfully - schedule_id={schedule_id}, updated_fields={updated_fields}")
            
            return jsonify({
                'success': True,
                'message': 'Schedule updated successfully',
                'schedule': schedule.to_dict()
            })
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"[SCHEDULE_UPDATE] Error updating schedule: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    @app.route('/api/schedules/<int:schedule_id>', methods=['DELETE'])
    @require_user_key
    def delete_schedule(schedule_id, *args, **kwargs):
        """删除日程"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            
            logger.info(f"[SCHEDULE_DELETE] user_id={current_user.id}, schedule_id={schedule_id}")
            
            schedule = Schedule.query.filter_by(id=schedule_id, user_key=user_key).first()
            if not schedule:
                logger.warning(f"[SCHEDULE_DELETE] Schedule not found or access denied - schedule_id={schedule_id}, user_id={current_user.id}")
                return jsonify({
                    'success': False,
                    'error': 'Schedule not found or access denied'
                }), 404
            
            schedule_title = schedule.title
            db.session.delete(schedule)
            db.session.commit()
            
            logger.info(f"[SCHEDULE_DELETE] Schedule deleted successfully - schedule_id={schedule_id}, title={schedule_title}, user_id={current_user.id}")
            
            return jsonify({
                'success': True,
                'message': 'Schedule deleted successfully'
            })
        except Exception as e:
            db.session.rollback()
            logger.error(f"[SCHEDULE_DELETE] Error deleting schedule: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
    # ========== 图片生成接口 ==========
    
    @app.route('/api/schedules/image', methods=['GET'])
    @require_user_key
    def get_schedules_image(*args, **kwargs):
        """获取日程图片（用于墨水屏显示）"""
        try:
            user_key = kwargs.get('user_key')
            current_user = kwargs.get('current_user')
            
            # 获取查询参数
            days = int(request.args.get('days', 7))  # 默认显示7天
            theme = request.args.get('theme', 'light')  # light/dark
            screen_size = request.args.get('size')  # 墨水屏尺寸：'4.2' 或 '7.5'
            
            # 验证尺寸参数
            from config import Config
            if screen_size and screen_size not in Config.EINK_SCREEN_SIZES:
                valid_sizes = ', '.join(Config.EINK_SCREEN_SIZES.keys())
                logger.warning(f"[IMAGE_GENERATE] Invalid screen size: {screen_size}, valid sizes: {valid_sizes}")
                return jsonify({
                    'success': False,
                    'error': f'Invalid screen size. Valid sizes: {valid_sizes}'
                }), 400
            
            logger.info(f"[IMAGE_GENERATE] user_id={current_user.id}, days={days}, theme={theme}, size={screen_size or 'default'}")
            
            # 计算日期范围
            start_date = date.today()
            end_date = start_date + timedelta(days=days-1)
            
            # 获取该用户的日程
            query = Schedule.query.filter_by(user_key=user_key)
            all_schedules = query.all()
            
            logger.debug(f"[IMAGE_GENERATE] Found {len(all_schedules)} base schedules for user_id={current_user.id}")
            
            # 整理日程数据
            schedules_by_date = {}
            for schedule in all_schedules:
                recurrence_dates = schedule.get_recurrence_dates(start_date, end_date)
                for occurrence_date in recurrence_dates:
                    date_str = occurrence_date.date().isoformat()
                    if date_str not in schedules_by_date:
                        schedules_by_date[date_str] = []
                    
                    schedules_by_date[date_str].append({
                        'title': schedule.title,
                        'content': schedule.content,
                        'time': occurrence_date.strftime('%H:%M'),
                        'event_type': schedule.event_type
                    })
            
            total_occurrences = sum(len(schedules) for schedules in schedules_by_date.values())
            logger.debug(f"[IMAGE_GENERATE] Generated {total_occurrences} schedule occurrences across {len(schedules_by_date)} dates")
            
            # 生成图片（传递尺寸参数）
            img = generate_schedule_image(schedules_by_date, theme=theme, screen_size=screen_size)
            
            # 转换为字节流（BMP 格式，便于墨水屏显示）
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='BMP')
            img_byte_arr.seek(0)
            
            image_size = img_byte_arr.tell()
            image_dimensions = f"{img.width}x{img.height}"
            logger.info(f"[IMAGE_GENERATE] Image generated successfully - format=BMP, dimensions={image_dimensions}, size={image_size} bytes, user_id={current_user.id}")
            
            return send_file(img_byte_arr, mimetype='image/bmp', download_name='schedule.bmp')
            
        except Exception as e:
            logger.error(f"[IMAGE_GENERATE] Error generating image: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
