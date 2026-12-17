import chardet


def detect_encoding(file_path):
    """检测文件编码，确保中文不乱码"""
    with open(file_path, 'rb') as f:
        raw_data = f.read(30000)
        result = chardet.detect(raw_data)
        encoding = result['encoding'] or 'utf-8'
        confidence = result['confidence']
        print(f"chardet 检测: {encoding}，置信度: {confidence:.2%}")

        # 置信度过低或编码可疑时，尝试 gb18030 兜底
        if confidence < 0.8 or encoding.lower() in ('koi8-u', 'koi8-r', 'iso-8859-1', 'windows-1252'):
            with open(file_path, 'rb') as f:
                raw_all = f.read()
            try:
                raw_all.decode('gb18030')
                print("⚠️  改用 gb18030 兜底")
                return 'gb18030'
            except Exception:
                pass

        return encoding
