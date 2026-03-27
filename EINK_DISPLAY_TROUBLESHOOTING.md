# 墨水屏显示背景偏灰问题排查指南

## 问题现象
在墨水屏上显示时，背景不是纯白色，看起来有点灰色。

## 可能原因分析

### 1. **图片颜色模式问题** ⚠️ 最常见

**当前实现：**
- 使用 `'L'` 模式（8位灰度，0-255）
- 白色使用 255，黑色使用 0

**问题：**
- 某些墨水屏驱动可能期望 1 位黑白（二值化）格式
- 8位灰度可能被墨水屏解释为中间灰度值

**验证方法：**
```python
# 检查图片模式
print(f"Image mode: {img.mode}")  # 应该是 'L' 或 '1'
print(f"Image size: {img.size}")
```

**解决方案：**
- 方案A：转换为 1 位黑白模式（推荐）
- 方案B：确保所有像素值严格为 0 或 255

### 2. **BMP 格式变体问题**

**当前实现：**
```python
img.save(img_byte_arr, format='BMP')
```

**问题：**
- PIL 默认保存的 BMP 可能是 24 位 RGB 格式
- 即使源图是灰度，保存时可能转换为 RGB
- 墨水屏可能需要特定的 BMP 格式

**验证方法：**
```bash
# 使用 file 命令检查 BMP 格式
file schedule.bmp
# 应该显示类似：BMP image data, 400 x 300, 8-bit grayscale
```

**解决方案：**
- 明确指定 BMP 格式参数
- 使用 1 位黑白模式保存

### 3. **墨水屏驱动/固件问题**

**可能原因：**
- 墨水屏驱动可能对图片格式有特殊要求
- 某些墨水屏需要特定的颜色深度
- 驱动可能对灰度值进行了映射/转换

**排查方法：**
- 查看墨水屏的文档/规格说明
- 检查驱动代码中的图片处理逻辑
- 尝试使用其他工具生成的纯黑白图片测试

### 4. **图片保存时的压缩/转换**

**可能原因：**
- PIL 保存 BMP 时可能进行了某些转换
- 字节流处理可能引入了问题

**验证方法：**
```python
# 检查保存后的图片
saved_img = Image.open(img_byte_arr)
print(f"Saved image mode: {saved_img.mode}")
# 检查像素值
pixels = list(saved_img.getdata())
print(f"Unique pixel values: {set(pixels)}")  # 应该只有 0 和 255
```

### 5. **墨水屏硬件特性**

**可能原因：**
- 墨水屏本身可能有轻微的底色（不是纯白）
- 这是硬件特性，无法通过软件完全解决
- 但可以通过优化图片来改善

## 解决方案（按优先级）

### 方案1：转换为 1 位黑白模式（最推荐）

**优点：**
- 确保只有纯黑（0）和纯白（1）
- 文件更小
- 兼容性最好

**实现：**
```python
# 在保存前转换为 1 位模式
img = img.convert('1')  # 转换为 1 位黑白
img.save(img_byte_arr, format='BMP')
```

### 方案2：二值化处理（确保纯黑白）

**实现：**
```python
# 使用阈值二值化，确保所有像素都是 0 或 255
import numpy as np
img_array = np.array(img)
# 将接近白色的值（> 240）设为 255，其他设为 0
img_array = np.where(img_array > 240, 255, 0).astype(np.uint8)
img = Image.fromarray(img_array, mode='L')
```

### 方案3：明确指定 BMP 格式参数

**实现：**
```python
# 保存时明确指定格式
img.save(img_byte_arr, format='BMP', mode='1')  # 1位黑白
# 或
img.save(img_byte_arr, format='BMP', compress_level=0)  # 无压缩
```

### 方案4：使用 dithering 参数

**实现：**
```python
# 转换为 1 位时使用无抖动
img = img.convert('1', dither=Image.NONE)
```

### 方案5：后处理确保纯色

**实现：**
```python
# 保存后重新加载并检查
img_byte_arr.seek(0)
img = Image.open(img_byte_arr)
# 强制将所有非纯黑像素设为纯白
img = img.point(lambda x: 0 if x < 128 else 255, mode='1')
```

## 推荐的完整解决方案

结合多种方法，确保最佳效果：

```python
def ensure_pure_bw_image(img):
    """确保图片是纯黑白（0 或 255）"""
    # 1. 转换为灰度（如果还不是）
    if img.mode != 'L':
        img = img.convert('L')
    
    # 2. 二值化：阈值处理
    import numpy as np
    img_array = np.array(img)
    # 所有 > 240 的像素设为 255（纯白），其他设为 0（纯黑）
    img_array = np.where(img_array > 240, 255, 0).astype(np.uint8)
    img = Image.fromarray(img_array, mode='L')
    
    # 3. 转换为 1 位黑白模式（可选，但推荐）
    img = img.convert('1', dither=Image.NONE)
    
    return img
```

## 测试方法

### 1. 检查生成的图片
```python
# 在代码中添加调试
img_byte_arr.seek(0)
test_img = Image.open(img_byte_arr)
print(f"Mode: {test_img.mode}")
print(f"Unique values: {set(test_img.getdata()[:1000])}")  # 检查前1000个像素
```

### 2. 使用图像工具检查
```bash
# 使用 ImageMagick 检查
identify -verbose schedule.bmp | grep -i "depth\|type\|colors"

# 使用 PIL 检查
python -c "from PIL import Image; img = Image.open('schedule.bmp'); print(f'Mode: {img.mode}, Unique: {len(set(img.getdata()))}')"
```

### 3. 在墨水屏上测试
- 生成测试图片（纯白背景 + 纯黑文字）
- 在墨水屏上显示
- 观察背景是否纯白

## 代码修改建议

在 `routes.py` 的图片保存部分：

```python
# 生成图片
img = generate_schedule_image(schedules_by_date, theme=theme, screen_size=screen_size)

# 确保纯黑白
img = ensure_pure_bw_image(img)

# 保存为 BMP
img_byte_arr = io.BytesIO()
img.save(img_byte_arr, format='BMP')
```

或在 `image_generator.py` 的返回前：

```python
# 在 return img 之前
img = img.convert('1', dither=Image.NONE)  # 转换为1位黑白
return img
```

## 墨水屏特定优化

某些墨水屏可能需要：

1. **特定的分辨率**：确保图片尺寸完全匹配屏幕分辨率
2. **特定的颜色顺序**：某些墨水屏需要 BGR 而不是 RGB
3. **特定的文件头**：某些墨水屏需要特定格式的 BMP 头

建议查看你的墨水屏驱动文档或示例代码。
