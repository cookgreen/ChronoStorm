from pathlib import Path

class IniParser:
    def __init__(self, data=None, filepath=None):
        """
        支持直接从 VFS 的 bytes 载入，或从本地硬盘载入
        """
        self.sections = {}
        
        if filepath:
            # 兼容读取外部自定义的 mod 文件
            self._parse(self.decode(Path(filepath).read_bytes()))
        elif data is not None:
            self._parse(self.decode(data))
        else:
            raise ValueError("必须提供 data_bytes 或 filepath")

    def _parse(self, text):
        current_section = None
        
        for line in text.splitlines():
            # 1. 剔除';' 注释
            line = line.split(';')[0].strip()
            
            # 2. 跳过空行
            if not line:
                continue
                
            # 3. 解析 Section 节点 [NodeName]
            if line.startswith('[') and line.endswith(']'):
                name = line[1:-1].strip()
                current_section = next((s for s in self.sections if s.casefold() == name.casefold()), name)
                if current_section not in self.sections:
                    self.sections[current_section] = {}
            
            # 4. 解析 Key=Value 对
            elif current_section is not None and '=' in line:
                # 只在第一个等号处分割，防止 value 里也有等号
                key, value = line.split('=', 1)
                entries = self.sections[current_section]
                name = key.strip()
                name = next((k for k in entries if k.casefold() == name.casefold()), name)
                if name:
                    entries[name] = value.strip()
                
                
    def get_string(self, section, key, default=""):
        return self.section(section).get(key.casefold(), default)

    def get_int(self, section, key, default=0):
        val = self.get_string(section, key)
        try:
            return int(val)
        except ValueError:
            return default

    def get_float(self, section, key, default=0.0):
        val = self.get_string(section, key)
        try:
            return float(val)
        except ValueError:
            return default

    def get_bool(self, section, key, default=False):
        val = self.get_string(section, key).lower()
        if val in ['yes', 'true', '1']:
            return True
        if val in ['no', 'false', '0']:
            return False
        return default

    @staticmethod
    def decode(data):
        if isinstance(data, str):
            return data.lstrip('\ufeff')
        if data.startswith((b'\xff\xfe', b'\xfe\xff')):
            return data.decode('utf-16')
        try:
            return data.decode('utf-8-sig')
        except UnicodeDecodeError:
            return data.decode('cp1252', errors='replace')

    def section(self, name):
        result = {}
        for section, entries in self.sections.items():
            if section.casefold() == name.casefold():
                result.update((k.casefold(), v) for k, v in entries.items())
        return result

    @classmethod
    def load(cls, filename, assets, loose_dir='assets/ini'):
        path = Path(loose_dir) / filename
        data = path.read_bytes() if path.is_file() else assets.get_file(filename)
        if data is None:
            raise FileNotFoundError(filename)
        return cls(data=data)
