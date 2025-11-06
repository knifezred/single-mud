"""
存档加密模块
提供游戏存档的加密和解密功能
"""
import base64
import hashlib
import os
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding
import config


class Encryption:
    """加密工具类，提供数据的加密和解密功能"""
    
    def __init__(self, password: str = None):
        # 使用配置文件中的默认密码或生成随机密码
        if password:
            self.password = password
        else:
            # 尝试从配置获取默认密码
            default_password = getattr(config, 'DEFAULT_ENCRYPTION_PASSWORD', None)
            if default_password:
                self.password = default_password
            else:
                # 生成基于机器信息的密码
                self.password = self._generate_machine_password()
        
        # 获取加密算法和模式配置
        self.algorithm = getattr(config, 'ENCRYPTION_ALGORITHM', 'AES')
        self.key_length = getattr(config, 'ENCRYPTION_KEY_LENGTH', 32)  # AES-256
        self.mode = getattr(config, 'ENCRYPTION_MODE', 'CBC')
        
        # 生成加密密钥
        self.key = self._derive_key(self.password)
        
        # 使用默认后端
        self.backend = default_backend()
    
    def encrypt(self, plaintext: str) -> bytes:
        """加密文本数据
        
        Args:
            plaintext: 要加密的文本
            
        Returns:
            bytes: 加密后的数据
        """
        try:
            # 转换为字节
            plaintext_bytes = plaintext.encode('utf-8')
            
            # 生成随机IV
            iv_length = algorithms.AES.block_size // 8
            iv = os.urandom(iv_length)
            
            # 创建填充器
            padder = padding.PKCS7(algorithms.AES.block_size).padder()
            padded_data = padder.update(plaintext_bytes) + padder.finalize()
            
            # 创建加密器
            cipher = Cipher(algorithms.AES(self.key), modes.CBC(iv), backend=self.backend)
            encryptor = cipher.encryptor()
            
            # 加密数据
            encrypted_data = encryptor.update(padded_data) + encryptor.finalize()
            
            # 合并IV和加密数据
            result = iv + encrypted_data
            
            # 编码为base64
            return base64.b64encode(result)
            
        except Exception as e:
            # 加密失败时抛出异常
            raise RuntimeError(f"加密失败: {str(e)}")
    
    def decrypt(self, encrypted_data: bytes) -> str:
        """解密数据
        
        Args:
            encrypted_data: 加密的数据
            
        Returns:
            str: 解密后的文本
        """
        try:
            # 解码base64
            raw_data = base64.b64decode(encrypted_data)
            
            # 提取IV
            iv_length = algorithms.AES.block_size // 8
            iv = raw_data[:iv_length]
            ciphertext = raw_data[iv_length:]
            
            # 创建解密器
            cipher = Cipher(algorithms.AES(self.key), modes.CBC(iv), backend=self.backend)
            decryptor = cipher.decryptor()
            
            # 解密数据
            padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
            
            # 去除填充
            unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
            plaintext_bytes = unpadder.update(padded_plaintext) + unpadder.finalize()
            
            # 转换为字符串
            return plaintext_bytes.decode('utf-8')
            
        except Exception as e:
            # 解密失败时抛出异常
            raise RuntimeError(f"解密失败: {str(e)}")
    
    def _derive_key(self, password: str) -> bytes:
        """从密码派生加密密钥
        
        Args:
            password: 用户密码
            
        Returns:
            bytes: 加密密钥
        """
        # 使用SHA-256派生密钥
        hash_object = hashlib.sha256(password.encode('utf-8'))
        return hash_object.digest()[:self.key_length]
    
    def _generate_machine_password(self) -> str:
        """生成基于机器信息的密码
        
        Returns:
            str: 生成的密码
        """
        try:
            # 获取一些系统信息作为熵源
            entropy_sources = []
            
            # 主机名
            hostname = os.uname().nodename if hasattr(os, 'uname') else 'unknown_host'
            entropy_sources.append(hostname)
            
            # 当前用户ID
            user_id = str(os.getuid()) if hasattr(os, 'getuid') else 'unknown_user'
            entropy_sources.append(user_id)
            
            # 随机数
            random_bytes = os.urandom(16)
            entropy_sources.append(base64.b64encode(random_bytes).decode('utf-8'))
            
            # 组合熵源
            combined = '|'.join(entropy_sources)
            
            # 生成哈希
            password_hash = hashlib.sha256(combined.encode('utf-8')).hexdigest()
            
            return password_hash
            
        except Exception:
            # 如果无法获取系统信息，生成完全随机的密码
            return base64.b64encode(os.urandom(32)).decode('utf-8')
    
    def change_password(self, new_password: str) -> None:
        """更改加密密码
        
        Args:
            new_password: 新密码
        """
        self.password = new_password
        self.key = self._derive_key(new_password)
    
    def verify_password(self, password: str) -> bool:
        """验证密码是否正确
        
        Args:
            password: 要验证的密码
            
        Returns:
            bool: 密码是否正确
        """
        # 派生测试密钥
        test_key = self._derive_key(password)
        
        # 比较密钥
        return test_key == self.key
    
    def get_encryption_info(self) -> dict:
        """获取加密信息
        
        Returns:
            dict: 加密配置信息
        """
        return {
            "algorithm": self.algorithm,
            "key_length": self.key_length,
            "mode": self.mode,
            "has_custom_password": self.password != self._generate_machine_password()
        }
    
    def encrypt_file(self, input_path: str, output_path: str) -> bool:
        """加密文件
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            bool: 是否成功
        """
        try:
            # 读取文件内容
            with open(input_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 加密内容
            encrypted_data = self.encrypt(content)
            
            # 写入文件
            with open(output_path, 'wb') as f:
                f.write(encrypted_data)
            
            return True
            
        except Exception:
            return False
    
    def decrypt_file(self, input_path: str, output_path: str) -> bool:
        """解密文件
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            bool: 是否成功
        """
        try:
            # 读取文件内容
            with open(input_path, 'rb') as f:
                encrypted_data = f.read()
            
            # 解密内容
            decrypted_content = self.decrypt(encrypted_data)
            
            # 写入文件
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(decrypted_content)
            
            return True
            
        except Exception:
            return False


# 为了向后兼容，提供简单的加密函数
def simple_encrypt(text: str, key: str = None) -> str:
    """简单的加密函数，用于向后兼容
    
    Args:
        text: 要加密的文本
        key: 加密密钥
        
    Returns:
        str: 加密后的文本
    """
    encryptor = Encryption(key) if key else Encryption()
    encrypted_bytes = encryptor.encrypt(text)
    return encrypted_bytes.decode('utf-8')


def simple_decrypt(encrypted_text: str, key: str = None) -> str:
    """简单的解密函数，用于向后兼容
    
    Args:
        encrypted_text: 加密的文本
        key: 解密密钥
        
    Returns:
        str: 解密后的文本
    """
    decryptor = Encryption(key) if key else Encryption()
    return decryptor.decrypt(encrypted_text.encode('utf-8'))


# 加密强度检测
def check_encryption_strength(password: str) -> dict:
    """检测密码强度
    
    Args:
        password: 要检测的密码
        
    Returns:
        dict: 密码强度信息
    """
    # 初始化分数和反馈
    score = 0
    feedback = []
    
    # 检查长度
    if len(password) >= 12:
        score += 3
        feedback.append("✓ 长度足够")
    elif len(password) >= 8:
        score += 2
        feedback.append("✓ 长度尚可")
    else:
        feedback.append("✗ 长度过短")
    
    # 检查是否包含数字
    if any(char.isdigit() for char in password):
        score += 1
        feedback.append("✓ 包含数字")
    else:
        feedback.append("✗ 缺少数字")
    
    # 检查是否包含小写字母
    if any(char.islower() for char in password):
        score += 1
        feedback.append("✓ 包含小写字母")
    else:
        feedback.append("✗ 缺少小写字母")
    
    # 检查是否包含大写字母
    if any(char.isupper() for char in password):
        score += 1
        feedback.append("✓ 包含大写字母")
    else:
        feedback.append("✗ 缺少大写字母")
    
    # 检查是否包含特殊字符
    special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
    if any(char in special_chars for char in password):
        score += 2
        feedback.append("✓ 包含特殊字符")
    else:
        feedback.append("✗ 缺少特殊字符")
    
    # 评估强度
    if score >= 8:
        strength = "强"
    elif score >= 5:
        strength = "中"
    else:
        strength = "弱"
    
    return {
        "score": score,
        "strength": strength,
        "feedback": feedback
    }


# 加密工具示例用法
def main():
    # 创建加密工具
    encryptor = Encryption("secure_password_123")
    
    # 测试加密和解密
    original_text = "这是一段需要加密的游戏存档数据。"
    print(f"原始文本: {original_text}")
    
    encrypted_data = encryptor.encrypt(original_text)
    print(f"加密后: {encrypted_data}")
    
    decrypted_text = encryptor.decrypt(encrypted_data)
    print(f"解密后: {decrypted_text}")
    
    # 测试密码强度
    strength = check_encryption_strength("secure_password_123")
    print(f"\n密码强度: {strength['strength']} (分数: {strength['score']}/9)")
    for item in strength['feedback']:
        print(f"  {item}")


if __name__ == "__main__":
    main()