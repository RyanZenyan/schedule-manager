from PIL import Image, ImageDraw, ImageFont
from datetime import datetime, date, timedelta
import calendar
from config import Config


def _get_weekday_cn(d: date) -> str:
    return ['一', '二', '三', '四', '五', '六', '日'][d.weekday()]


def _join_titles(day_schedules, max_len: int) -> str:
    """拼接某一天所有日程标题，超长截断"""
    titles = [s['title'] for s in day_schedules] or ['无日程']
    text = '、'.join(titles)
    return text if len(text) <= max_len else text[:max_len] + '...'


def _ensure_pure_bw_image(img):
    """确保图片是纯黑白（0 或 255），解决墨水屏背景偏灰问题
    
    处理步骤：
    1. 确保是灰度模式
    2. 使用阈值二值化：所有像素值 > 240 的设为 255（纯白），其他设为 0（纯黑）
    3. 转换为 1 位黑白模式（1-bit），确保墨水屏最佳显示效果
    """
    # 1. 确保是灰度模式
    if img.mode != 'L':
        img = img.convert('L')
    
    # 2. 二值化处理：使用 point() 方法进行阈值处理
    # 阈值 240：> 240 的像素设为 255（纯白），<= 240 的设为 0（纯黑）
    img = img.point(lambda x: 255 if x > 240 else 0, mode='L')
    
    # 3. 转换为 1 位黑白模式（1-bit），确保墨水屏最佳显示效果
    # 使用 NONE 抖动，避免产生中间灰度
    img = img.convert('1', dither=Image.NONE)
    
    return img


def generate_schedule_image(schedules_by_date, theme='light', screen_size=None):
    """生成日程图片（8位灰度，仅黑白）
    
    - 4.2 寸：上半部分「今天详细卡片」，下半部分「后 6 天仅标题」
    - 7.5 寸：左侧同 4.2 寸，右侧为当天日期 + 当月日历
    - 输出 BMP 时使用 8 位灰度（L 模式），实际仅用 0/255（黑/白）
    """
    # 根据屏幕尺寸确定图片尺寸
    if screen_size and screen_size in Config.EINK_SCREEN_SIZES:
        image_width, image_height = Config.EINK_SCREEN_SIZES[screen_size]
    else:
        image_width, image_height = Config.IMAGE_WIDTH, Config.IMAGE_HEIGHT
    
    # 字体大小
    if screen_size == '4.2':
        # 当天信息字号调大2倍
        title_font_size = 28  # 14 * 2
        small_font_size = 22  # 11 * 2 (用于时间)
        schedule_font_size = 20  # 10 * 2 (用于日程标题)
        # 后面2天字号适当调大（比原来大约1.8倍）
        next_days_title_font_size = 20  # 11 * 1.8
        next_days_schedule_font_size = 18  # 10 * 1.8
    elif screen_size == '7.5':
        title_font_size = 20
        small_font_size = 14
        schedule_font_size = 12
        next_days_title_font_size = small_font_size
        next_days_schedule_font_size = schedule_font_size
    else:
        title_font_size = 18
        small_font_size = 13
        schedule_font_size = 11
        next_days_title_font_size = small_font_size
        next_days_schedule_font_size = schedule_font_size
    
    WHITE, BLACK = 255, 0
    img = Image.new('L', (image_width, image_height), color=WHITE)
    draw = ImageDraw.Draw(img)
    
    try:
        title_font = ImageFont.truetype(Config.FONT_PATH, title_font_size)
        small_font = ImageFont.truetype(Config.FONT_PATH, small_font_size)
        schedule_font = ImageFont.truetype(Config.FONT_PATH, schedule_font_size)
        # 为4.2寸后面2天创建单独的字体
        if screen_size == '4.2':
            next_days_title_font = ImageFont.truetype(Config.FONT_PATH, next_days_title_font_size)
            next_days_schedule_font = ImageFont.truetype(Config.FONT_PATH, next_days_schedule_font_size)
        else:
            next_days_title_font = small_font
            next_days_schedule_font = schedule_font
    except Exception:
        title_font = ImageFont.load_default()
        small_font = ImageFont.load_default()
        schedule_font = ImageFont.load_default()
        if screen_size == '4.2':
            next_days_title_font = ImageFont.load_default()
            next_days_schedule_font = ImageFont.load_default()
        else:
            next_days_title_font = ImageFont.load_default()
            next_days_schedule_font = ImageFont.load_default()
    
    today = date.today()
    today_str = today.isoformat()
    today_schedules = schedules_by_date.get(today_str, [])
    
    # 未来天数数据（4.2寸显示2天，其他尺寸显示6天）
    next_days = []
    days_count = 2 if screen_size == '4.2' else 6
    for i in range(1, days_count + 1):
        d = today + timedelta(days=i)
        ds = d.isoformat()
        next_days.append((d, schedules_by_date.get(ds, [])))
    
    # ========== 4.2 寸布局：今天详细 + 后 2 天标题 ==========
    if screen_size == '4.2':
        margin = 4
        y = margin
        # 顶部：今天标题
        header_text = f"今天 {today.month}/{today.day} 周{_get_weekday_cn(today)}"
        draw.text((margin, y), header_text, fill=BLACK, font=title_font)
        y += title_font_size + 2
        draw.line([(margin, y), (image_width - margin, y)], fill=BLACK, width=1)
        y += 2
        
        # 今天日程卡片（字号调大后，适当增加卡片高度和间距）
        card_height = 60  # 从32增加到60，适应大字号
        max_cards = 3
        for idx, s in enumerate(today_schedules[:max_cards]):
            top = y + idx * (card_height + 4)  # 间距从2增加到4
            bottom = top + card_height
            left = margin
            right = image_width - margin
            # 白底黑边
            draw.rectangle([left, top, right, bottom], outline=BLACK, fill=WHITE, width=1)
            time_text = s.get('time', '')
            draw.text((left + 4, top + 4), time_text, fill=BLACK, font=small_font)  # 内边距从2增加到4
            title = s.get('title', '')
            # 字号调大后，可以显示更多字符（从10增加到15）
            title_display = title[:15] + ('...' if len(title) > 15 else '')
            draw.text((left + 4, top + 4 + small_font_size + 2), title_display, fill=BLACK, font=schedule_font)
        
        # 后 2 天：仅标题列表（字号适当调大）
        # 下方区域起点
        week_start_y = margin + (title_font_size + 2) + 1 + max_cards * (card_height + 4) + 4
        if week_start_y < image_height * 0.5:
            week_start_y = int(image_height * 0.5)
        draw.line([(margin, week_start_y), (image_width - margin, week_start_y)], fill=BLACK, width=1)
        week_start_y += 2
        draw.text((margin, week_start_y), "后 2 天", fill=BLACK, font=small_font)
        week_start_y += small_font_size + 2
        
        # 只显示2天，平均分配高度
        row_height = (image_height - week_start_y - margin) // 2 if next_days else 0
        max_title_len = 14  # 保持原有长度限制
        for i, (d, day_scheds) in enumerate(next_days):
            if row_height <= 0:
                break
            row_top = week_start_y + i * row_height
            date_label = f"{d.month}/{d.day}"
            titles = _join_titles(day_scheds, max_title_len)
            # 使用调大后的字体
            draw.text((margin, row_top), date_label, fill=BLACK, font=next_days_title_font)
            draw.text((margin + 50, row_top), titles, fill=BLACK, font=next_days_schedule_font)  # 间距从40增加到50
        
        # 确保图片是纯黑白，解决墨水屏背景偏灰问题
        img = _ensure_pure_bw_image(img)
        return img
    
    # ========== 7.5 寸布局：左侧今天 + 6 天，右侧日期 + 月历 ==========
    if screen_size == '7.5':
        margin = 10
        left_width = int(image_width * 0.72)
        right_x = left_width + 2
        
        # 左侧：今天 + 后 6 天
        y = margin
        header_text = f"今天 {today.month}/{today.day} 周{_get_weekday_cn(today)}"
        draw.text((margin, y), header_text, fill=BLACK, font=title_font)
        y += title_font_size + 4
        draw.line([(margin, y), (left_width - margin, y)], fill=BLACK, width=1)
        y += 3
        
        card_height = 40
        max_cards = 5
        for idx, s in enumerate(today_schedules[:max_cards]):
            top = y + idx * (card_height + 3)
            bottom = top + card_height
            left = margin
            right = left_width - margin
            draw.rectangle([left, top, right, bottom], outline=BLACK, fill=WHITE, width=1)
            time_text = s.get('time', '')
            draw.text((left + 3, top + 3), time_text, fill=BLACK, font=small_font)
            title = s.get('title', '')
            draw.text((left + 3, top + 3 + small_font_size + 1), title[:16] + ('...' if len(title) > 16 else ''), fill=BLACK, font=schedule_font)
        
        week_start_y = margin + (title_font_size + 4) + max_cards * (card_height + 3) + 6
        if week_start_y < image_height * 0.5:
            week_start_y = int(image_height * 0.5)
        draw.line([(margin, week_start_y), (left_width - margin, week_start_y)], fill=BLACK, width=1)
        week_start_y += 3
        draw.text((margin, week_start_y), "后 6 天", fill=BLACK, font=small_font)
        week_start_y += small_font_size + 3
        
        row_height = (image_height - week_start_y - margin) // 6 if next_days else 0
        max_title_len = 20
        for i, (d, day_scheds) in enumerate(next_days):
            if row_height <= 0:
                break
            row_top = week_start_y + i * row_height
            date_label = f"{d.month}/{d.day}"
            titles = _join_titles(day_scheds, max_title_len)
            draw.text((margin, row_top), date_label, fill=BLACK, font=small_font)
            draw.text((margin + 48, row_top), titles, fill=BLACK, font=schedule_font)
        
        # 右侧：当天日期 + 当月日历
        day_num = today.day
        weekday_cn = _get_weekday_cn(today)
        month_year_text = f"{today.year}年{today.month}月"
        
        # 日期大号区
        big_y = margin + 4
        center_x = right_x + (image_width - right_x) // 2
        big_day_text = str(day_num)
        w, h = draw.textsize(big_day_text, font=title_font)
        draw.text((center_x - w // 2, big_y), big_day_text, fill=BLACK, font=title_font)
        big_y += h + 4
        w, h = draw.textsize(month_year_text, font=small_font)
        draw.text((center_x - w // 2, big_y), month_year_text, fill=BLACK, font=small_font)
        big_y += h + 2
        weekday_text = f"周{weekday_cn}"
        w, h = draw.textsize(weekday_text, font=small_font)
        draw.text((center_x - w // 2, big_y), weekday_text, fill=BLACK, font=small_font)
        big_y += h + 8
        
        # 月历
        cal_top = big_y + 4
        cal_left = right_x + 4
        cal_right = image_width - margin
        cal_width = cal_right - cal_left
        col_width = cal_width / 7.0
        
        # 表头：一 二 三 四 五 六 日
        week_headers = ['一', '二', '三', '四', '五', '六', '日']
        for i, txt in enumerate(week_headers):
            x = cal_left + i * col_width
            w, h = draw.textsize(txt, font=small_font)
            draw.text((int(x + col_width / 2 - w / 2), cal_top), txt, fill=BLACK, font=small_font)
        cal_top += small_font_size + 2
        
        # 使用 calendar 生成当月
        cal = calendar.Calendar(firstweekday=0)  # 周一开头
        month_days = list(cal.itermonthdays(today.year, today.month))
        
        row_height = small_font_size + 4
        row = 0
        col = 0
        for day in month_days:
            if day == 0:
                col += 1
                if col >= 7:
                    col = 0
                    row += 1
                continue
            x = cal_left + col * col_width
            y = cal_top + row * row_height
            text = str(day)
            w, h = draw.textsize(text, font=small_font)
            # 高亮今天：黑底白字
            if day == today.day:
                # 小矩形背景
                pad_x = 2
                pad_y = 1
                draw.rectangle(
                    [
                        int(x + col_width / 2 - w / 2) - pad_x,
                        y - pad_y,
                        int(x + col_width / 2 + w / 2) + pad_x,
                        y + h + pad_y,
                    ],
                    fill=BLACK,
                    outline=BLACK,
                )
                draw.text((int(x + col_width / 2 - w / 2), y), text, fill=WHITE, font=small_font)
            else:
                draw.text((int(x + col_width / 2 - w / 2), y), text, fill=BLACK, font=small_font)
            
            col += 1
            if col >= 7:
                col = 0
                row += 1
        
        # 确保图片是纯黑白，解决墨水屏背景偏灰问题
        img = _ensure_pure_bw_image(img)
        return img
    
    # 其他尺寸：暂时使用 4.2 寸布局风格作为降级方案
    screen_size = '4.2'
    result_img = generate_schedule_image(schedules_by_date, theme=theme, screen_size=screen_size)
    # 确保图片是纯黑白
    result_img = _ensure_pure_bw_image(result_img)
    return result_img