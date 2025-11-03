"""
OKX API客户端
支持REST API和签名认证
"""
import hmac
import base64
import json
import time
from datetime import datetime
from typing import Optional, Dict, Any
import requests


class OKXClient:
    """OKX交易所API客户端"""
    
    def __init__(self, api_key: str, secret_key: str, passphrase: str, simulated: bool = False):
        """
        初始化OKX客户端
        
        Args:
            api_key: API密钥
            secret_key: 密钥
            passphrase: API密码
            simulated: 是否使用模拟盘
        """
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.simulated = simulated
        
        # 基础URL
        if simulated:
            self.base_url = 'https://www.okx.com'  # 模拟盘使用相同URL
        else:
            self.base_url = 'https://www.okx.com'
        
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'OK-ACCESS-KEY': self.api_key,
        })
    
    def _generate_signature(self, timestamp: str, method: str, request_path: str, body: str = '') -> str:
        """
        生成签名
        
        Args:
            timestamp: 时间戳
            method: 请求方法(GET/POST)
            request_path: 请求路径
            body: 请求体
            
        Returns:
            签名字符串
        """
        message = timestamp + method + request_path + body
        mac = hmac.new(
            bytes(self.secret_key, encoding='utf8'),
            bytes(message, encoding='utf-8'),
            digestmod='sha256'
        )
        return base64.b64encode(mac.digest()).decode()
    
    def _request(self, method: str, endpoint: str, params: Optional[Dict] = None, 
                 data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        统一请求方法
        
        Args:
            method: 请求方法
            endpoint: API端点
            params: URL参数
            data: 请求体数据
            
        Returns:
            响应JSON数据
        """
        # 生成时间戳
        timestamp = datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'
        
        # 构建完整请求路径
        request_path = endpoint
        if params:
            query_string = '&'.join([f"{k}={v}" for k, v in params.items()])
            request_path += '?' + query_string
        
        # 构建请求体
        body = ''
        if data:
            body = json.dumps(data)
        
        # 生成签名
        signature = self._generate_signature(timestamp, method, endpoint, body)
        
        # 设置请求头
        headers = {
            'OK-ACCESS-KEY': self.api_key,
            'OK-ACCESS-SIGN': signature,
            'OK-ACCESS-TIMESTAMP': timestamp,
            'OK-ACCESS-PASSPHRASE': self.passphrase,
            'Content-Type': 'application/json'
        }
        
        if self.simulated:
            headers['x-simulated-trading'] = '1'
        
        # 发送请求
        url = self.base_url + request_path
        
        try:
            if method == 'GET':
                response = self.session.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = self.session.post(url, headers=headers, data=body, timeout=10)
            else:
                raise ValueError(f"不支持的请求方法: {method}")
            
            response.raise_for_status()
            return response.json()
        
        except requests.exceptions.RequestException as e:
            print(f"请求失败: {e}")
            return {'code': '-1', 'msg': str(e)}
    
    # ==================== 行情数据接口 ====================
    
    def get_ticker(self, inst_id: str) -> Dict:
        """
        获取单个产品行情
        
        Args:
            inst_id: 产品ID,如 SOL-USDT
            
        Returns:
            行情数据
        """
        endpoint = '/api/v5/market/ticker'
        params = {'instId': inst_id}
        return self._request('GET', endpoint, params=params)
    
    def get_tickers(self, inst_type: str = 'SPOT') -> Dict:
        """
        获取所有产品行情
        
        Args:
            inst_type: 产品类型,默认SPOT(现货)
            
        Returns:
            所有产品行情
        """
        endpoint = '/api/v5/market/tickers'
        params = {'instType': inst_type}
        return self._request('GET', endpoint, params=params)
    
    def get_order_book(self, inst_id: str, depth: int = 5) -> Dict:
        """
        获取深度数据
        
        Args:
            inst_id: 产品ID
            depth: 深度档位,默认5档
            
        Returns:
            深度数据
        """
        endpoint = '/api/v5/market/books'
        params = {'instId': inst_id, 'sz': str(depth)}
        return self._request('GET', endpoint, params=params)
    
    def get_candles(self, inst_id: str, bar: str = '1H', limit: int = 100) -> Dict:
        """
        获取K线数据
        
        Args:
            inst_id: 产品ID
            bar: K线周期,如 1m/5m/1H/1D
            limit: 数据条数
            
        Returns:
            K线数据
        """
        endpoint = '/api/v5/market/candles'
        params = {
            'instId': inst_id,
            'bar': bar,
            'limit': str(limit)
        }
        return self._request('GET', endpoint, params=params)
    
    # ==================== 账户接口 ====================
    
    def get_account_balance(self, ccy: Optional[str] = None) -> Dict:
        """
        查看账户余额
        
        Args:
            ccy: 币种,如USDT。不传则返回所有币种
            
        Returns:
            账户余额
        """
        endpoint = '/api/v5/account/balance'
        params = {'ccy': ccy} if ccy else {}
        return self._request('GET', endpoint, params=params)
    
    def get_positions(self, inst_type: str = 'SPOT', inst_id: Optional[str] = None) -> Dict:
        """
        查看持仓
        
        Args:
            inst_type: 产品类型
            inst_id: 产品ID
            
        Returns:
            持仓信息
        """
        endpoint = '/api/v5/account/positions'
        params = {'instType': inst_type}
        if inst_id:
            params['instId'] = inst_id
        return self._request('GET', endpoint, params=params)
    
    # ==================== 交易接口 ====================
    
    def place_order(self, inst_id: str, side: str, ord_type: str, 
                   size: str, price: Optional[str] = None, **kwargs) -> Dict:
        """
        下单
        
        Args:
            inst_id: 产品ID,如 SOL-USDT
            side: 订单方向 buy/sell
            ord_type: 订单类型 market/limit
            size: 委托数量
            price: 委托价格(限价单必填)
            **kwargs: 其他参数
            
        Returns:
            订单信息
        """
        endpoint = '/api/v5/trade/order'
        data = {
            'instId': inst_id,
            'tdMode': 'cash',  # 现货使用cash模式
            'side': side,
            'ordType': ord_type,
            'sz': str(size)
        }
        
        if price:
            data['px'] = str(price)
        
        # 合并其他参数
        data.update(kwargs)
        
        return self._request('POST', endpoint, data=data)
    
    def place_market_order(self, inst_id: str, side: str, size: str) -> Dict:
        """
        市价单
        
        Args:
            inst_id: 产品ID
            side: 方向 buy/sell
            size: 数量
            
        Returns:
            订单信息
        """
        return self.place_order(inst_id, side, 'market', size)
    
    def place_limit_order(self, inst_id: str, side: str, price: str, size: str) -> Dict:
        """
        限价单
        
        Args:
            inst_id: 产品ID
            side: 方向 buy/sell
            price: 价格
            size: 数量
            
        Returns:
            订单信息
        """
        return self.place_order(inst_id, side, 'limit', size, price)
    
    def cancel_order(self, inst_id: str, ord_id: str) -> Dict:
        """
        撤单
        
        Args:
            inst_id: 产品ID
            ord_id: 订单ID
            
        Returns:
            撤单结果
        """
        endpoint = '/api/v5/trade/cancel-order'
        data = {
            'instId': inst_id,
            'ordId': ord_id
        }
        return self._request('POST', endpoint, data=data)
    
    def cancel_all_orders(self, inst_id: str) -> int:
        """
        撤销产品的所有订单
        
        Args:
            inst_id: 产品ID
            
        Returns:
            撤销的订单数量
        """
        # 获取所有未成交订单
        orders_response = self.get_pending_orders(inst_id)
        
        if orders_response.get('code') != '0':
            return 0
        
        orders = orders_response.get('data', [])
        count = 0
        
        for order in orders:
            result = self.cancel_order(inst_id, order['ordId'])
            if result.get('code') == '0':
                count += 1
        
        return count
    
    def get_order(self, inst_id: str, ord_id: str) -> Dict:
        """
        获取订单信息
        
        Args:
            inst_id: 产品ID
            ord_id: 订单ID
            
        Returns:
            订单详情
        """
        endpoint = '/api/v5/trade/order'
        params = {
            'instId': inst_id,
            'ordId': ord_id
        }
        return self._request('GET', endpoint, params=params)
    
    def get_pending_orders(self, inst_id: Optional[str] = None, inst_type: str = 'SPOT') -> Dict:
        """
        获取未成交订单列表
        
        Args:
            inst_id: 产品ID
            inst_type: 产品类型
            
        Returns:
            未成交订单列表
        """
        endpoint = '/api/v5/trade/orders-pending'
        params = {'instType': inst_type}
        if inst_id:
            params['instId'] = inst_id
        return self._request('GET', endpoint, params=params)
    
    def get_order_history(self, inst_id: Optional[str] = None, 
                         inst_type: str = 'SPOT', limit: int = 100) -> Dict:
        """
        获取历史订单
        
        Args:
            inst_id: 产品ID
            inst_type: 产品类型
            limit: 返回数量
            
        Returns:
            历史订单
        """
        endpoint = '/api/v5/trade/orders-history'
        params = {
            'instType': inst_type,
            'limit': str(limit)
        }
        if inst_id:
            params['instId'] = inst_id
        return self._request('GET', endpoint, params=params)


if __name__ == '__main__':
    # 测试代码
    print("OKX API客户端加载成功")
    print("使用示例:")
    print("client = OKXClient(api_key='xxx', secret_key='xxx', passphrase='xxx', simulated=True)")
    print("ticker = client.get_ticker('SOL-USDT')")
