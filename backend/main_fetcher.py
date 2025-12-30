import akshare as ak
import pandas as pd
import numpy as np
from db_client import get_db_client
from datetime import datetime, date, timedelta

# 全局缓存，存储预先获取的市场数据
_market_data_cache = {}

def prefetch_market_data():
    """
    预先获取全市场行情数据并缓存，避免重复请求
    """
    global _market_data_cache
    
    print("正在预加载市场数据...")
    
    try:
        # A股实时行情
        print("  - 加载 A股 数据...")
        _market_data_cache['a_stock'] = ak.stock_zh_a_spot_em()
    except Exception as e:
        print(f"  警告: 加载 A股 数据失败 - {e}")
        _market_data_cache['a_stock'] = pd.DataFrame()
    
    try:
        # A股指数实时行情
        print("  - 加载 A股指数 数据...")
        _market_data_cache['a_index'] = ak.stock_zh_index_spot_em()
    except Exception as e:
        print(f"  警告: 加载 A股指数 数据失败 - {e}")
        _market_data_cache['a_index'] = pd.DataFrame()
    
    try:
        # ETF基金实时行情
        print("  - 加载 ETF基金 数据...")
        _market_data_cache['etf'] = ak.fund_etf_spot_em()
    except Exception as e:
        print(f"  警告: 加载 ETF基金 数据失败 - {e}")
        _market_data_cache['etf'] = pd.DataFrame()
    
    try:
        # 港股实时行情
        print("  - 加载 港股 数据...")
        _market_data_cache['hk_stock'] = ak.stock_hk_spot_em()
    except Exception as e:
        print(f"  警告: 加载 港股 数据失败 - {e}")
        _market_data_cache['hk_stock'] = pd.DataFrame()
    
    try:
        # 港股指数实时行情
        print("  - 加载 港股指数 数据...")
        _market_data_cache['hk_index'] = ak.stock_hk_index_spot_em()
    except Exception as e:
        print(f"  警告: 加载 港股指数 数据失败 - {e}")
        _market_data_cache['hk_index'] = pd.DataFrame()
    
    print("市场数据预加载完成！\n")


def fetch_and_store_daily_data():
    """
    每日数据抓取主函数。
    1. 获取实时行情，存入 stocks_daily（每标的每天一条，覆盖）。
    2. 若 stocks_monitoring 中 ref_high_price 为空，则计算 2019 至今最高价并存入。
    """
    print("开始数据抓取流程...")
    
    supabase = get_db_client()
    today_str = date.today().strftime('%Y-%m-%d')
    
    # 预先加载市场数据（一次性获取，后续直接查表）
    prefetch_market_data()
    
    # 1. 获取需要监控的股票列表
    response = supabase.table("stocks_monitoring").select("*").execute()
    monitored_stocks = response.data
    
    if not monitored_stocks:
        print("在 stocks_monitoring 表中未找到股票。")
        return

    print(f"找到 {len(monitored_stocks)} 只股票需要监控。")

    for stock in monitored_stocks:
        symbol = stock['symbol']
        stock_type = stock['type']
        name = stock['name']
        ref_high_price = stock.get('ref_high_price')
        
        print(f"\n正在处理: {name} ({symbol})...")

        try:
            # --- 获取实时/当日行情 ---
            realtime_data = fetch_realtime_quote(symbol, stock_type)
            
            if realtime_data is None:
                print(f"  警告: 未获取到 {symbol} 的实时数据。")
                continue
            
            # 构建 stocks_daily 记录
            daily_record = {
                'symbol': symbol,
                'trade_date': today_str,
                'open': clean_value(realtime_data.get('open')),
                'close': clean_value(realtime_data.get('close')),
                'high': clean_value(realtime_data.get('high')),
                'low': clean_value(realtime_data.get('low')),
                'volume': clean_int(realtime_data.get('volume')),
                'pct_chg': clean_value(realtime_data.get('pct_chg')),
                'adj_close': clean_value(realtime_data.get('close')), # 实时数据通常就是最新复权价
            }
            
            # Upsert 当日数据 (基于 symbol + trade_date 唯一约束)
            supabase.table("stocks_daily").upsert(daily_record, on_conflict='symbol,trade_date').execute()
            print(f"  已更新当日行情: 收盘价 {daily_record['close']}")

            # --- 计算并更新年度统计数据 (YTD, YearLow, MarketCap) ---
            # 注意: fetch_realtime_quote 已经尽可能提供了市值信息，现在补充 YTD 和 YearLow
            year_stats = calculate_year_stats(symbol, stock_type, daily_record['close'])
            
            if year_stats:
                # 更新到 stocks_daily (使用 update 而不是 upsert，因为上面已经创建了记录)
                # 或者直接合并 update
                stats_update = {
                    'ytd_pct_chg': clean_value(year_stats.get('ytd_pct_chg')),
                    'year_low_pct_chg': clean_value(year_stats.get('year_low_pct_chg')),
                    'total_mktcap': clean_value(realtime_data.get('total_mktcap')),
                    'circ_mktcap': clean_value(realtime_data.get('circ_mktcap'))
                }
                supabase.table("stocks_daily").update(stats_update).match({'symbol': symbol, 'trade_date': today_str}).execute()
                print(f"  已更新统计数据: YTD {stats_update['ytd_pct_chg']}%")


            # --- 初始化区间最高价（仅当 ref_high_price 为空时执行一次）---
            if ref_high_price is None:
                print(f"  首次运行，正在计算 2019 至今最高价...")
                high_data = calculate_high_since_2019(symbol, stock_type)
                
                if high_data:
                    update_data = {
                        'ref_high_price': high_data['price'],
                        'ref_high_date': high_data['date']
                    }
                    supabase.table("stocks_monitoring").update(update_data).eq('symbol', symbol).execute()
                    print(f"  已初始化区间最高价: {high_data['price']} ({high_data['date']})")
                else:
                    print(f"  警告: 无法计算 {symbol} 的区间最高价。")

            # --- 检查价格预警 ---
            alert_price = stock.get('alert_price')
            alert_condition = stock.get('alert_condition')
            is_triggered = stock.get('alert_triggered')
            
            if alert_price and not is_triggered:
                should_trigger = False
                curr_price = daily_record['close']
                
                # 简单判断: 如果有明确条件则检查条件
                if alert_condition == 'gte' and curr_price >= alert_price:
                    should_trigger = True
                elif alert_condition == 'lte' and curr_price <= alert_price:
                    should_trigger = True
                # 如果没有条件（比如手动改库），尝试根据"通常逻辑"或忽略
                # 这里只处理明确条件
                
                if should_trigger:
                    supabase.table("stocks_monitoring").update({'alert_triggered': True}).eq('symbol', symbol).execute()
                    print(f"  [预警触发] {symbol} 价格 {curr_price} 达到 {alert_condition} {alert_price}")

        except Exception as e:
            print(f"  错误: 处理 {symbol} 时发生异常 - {e}")

    print("\n数据抓取流程完成。")


def clean_value(val):
    """将 NaN/Inf 转换为 None，将 numpy 类型转换为 Python 原生类型"""
    if val is None:
        return None
    # 处理 numpy 类型
    if hasattr(val, 'item'):  # numpy scalar
        val = val.item()
    if isinstance(val, float) and (np.isnan(val) or np.isinf(val)):
        return None
    return val


def clean_int(val):
    """将数值转换为整数，用于 volume 等字段"""
    val = clean_value(val)
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def fetch_realtime_quote(symbol: str, stock_type: str) -> dict:
    """
    获取实时行情（从缓存中查询）。
    返回包含 open, close, high, low, volume, pct_chg 的字典。
    """
    global _market_data_cache
    
    if ':' in symbol:
        prefix, code = symbol.split(':')
    else:
        prefix, code = "UNKNOWN", symbol

    try:
        # --- A股个股 ---
        if prefix in ['SZ', 'SH'] and stock_type == 'stock':
            # 先尝试从 A 股数据中查找
            df = _market_data_cache.get('a_stock', pd.DataFrame())
            if not df.empty:
                row = df[df['代码'] == code]
                if not row.empty:
                    r = row.iloc[0]
                    return {
                        'open': r.get('今开'),
                        'close': r.get('最新价'),
                        'high': r.get('最高'),
                        'low': r.get('最低'),
                        'volume': r.get('成交量'),
                        'pct_chg': r.get('涨跌幅'),
                        'total_mktcap': r.get('总市值'),
                        'circ_mktcap': r.get('流通市值'),
                    }
            
            # A股找不到，尝试从 ETF 缓存中查找
            etf_df = _market_data_cache.get('etf', pd.DataFrame())
            if not etf_df.empty:
                row = etf_df[etf_df['代码'] == code]
                if not row.empty:
                    r = row.iloc[0]
                    print(f"  (在 ETF 数据中找到 {code})")
                    return {
                        'open': r.get('今开'),
                        'close': r.get('最新价'),
                        'high': r.get('最高'),
                        'low': r.get('最低'),
                        'volume': r.get('成交量'),
                        'pct_chg': r.get('涨跌幅'),
                        'total_mktcap': r.get('总市值'), # ETF可能有
                        'circ_mktcap': r.get('流通市值'),
                    }
        
        # --- A股指数 ---
        elif prefix in ['SZ', 'SH'] and stock_type == 'index':
            df = _market_data_cache.get('a_index', pd.DataFrame())
            if not df.empty:
                row = df[df['代码'] == code]
                if not row.empty:
                    r = row.iloc[0]
                    return {
                        'open': r.get('今开'),
                        'close': r.get('最新价'),
                        'high': r.get('最高'),
                        'low': r.get('最低'),
                        'volume': r.get('成交量'),
                        'pct_chg': r.get('涨跌幅'),
                    }
        
        # --- 港股 ---
        elif prefix == 'HK' and stock_type == 'stock':
            df = _market_data_cache.get('hk_stock', pd.DataFrame())
            if not df.empty:
                row = df[df['代码'] == code]
                if not row.empty:
                    r = row.iloc[0]
                    return {
                        'open': r.get('今开'),
                        'close': r.get('最新价'),
                        'high': r.get('最高'),
                        'low': r.get('最低'),
                        'volume': r.get('成交量'),
                        'pct_chg': r.get('涨跌幅'),
                        'total_mktcap': r.get('总市值') if '总市值' in r else r.get('mktcap'), # 港股可能用不同字段
                        'circ_mktcap': None, # 港股通常只关注总市值
                    }
        
        # --- 港股指数 ---
        elif prefix == 'HK' and stock_type == 'index':
            df = _market_data_cache.get('hk_index', pd.DataFrame())
            if not df.empty:
                row = df[df['代码'] == code]
                if not row.empty:
                    r = row.iloc[0]
                    return {
                        'open': r.get('今开'),
                        'close': r.get('最新价'),
                        'high': r.get('最高'),
                        'low': r.get('最低'),
                        'volume': r.get('成交量'),
                        'pct_chg': r.get('涨跌幅'),
                    }
        
        # --- 美股指数（无缓存，单独请求）---
        elif prefix == 'NASDAQ' and stock_type == 'index':
            df = ak.index_us_stock_sina(symbol=code)
            if not df.empty:
                df = df.reset_index()
                last = df.iloc[-1]
                return {
                    'open': last.get('open'),
                    'close': last.get('close'),
                    'high': last.get('high'),
                    'low': last.get('low'),
                    'volume': last.get('volume'),
                    'pct_chg': None,
                }

    except Exception as e:
        print(f"  获取实时行情失败: {e}")
    
    return None


def calculate_high_since_2019(symbol: str, stock_type: str) -> dict:
    """
    计算 2019-01-01 至今的最高价及其日期。
    返回 {'price': xxx, 'date': 'YYYY-MM-DD'} 或 None。
    """
    if ':' in symbol:
        prefix, code = symbol.split(':')
    else:
        prefix, code = "UNKNOWN", symbol
    
    try:
        df = pd.DataFrame()
        
        # --- A股个股 ---
        if prefix in ['SZ', 'SH'] and stock_type == 'stock':
            # 先尝试从 A 股历史接口获取
            try:
                df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date="20190101", adjust="qfq")
                if not df.empty:
                    df = df.rename(columns={'日期': 'date', '收盘': 'close'})
            except Exception:
                df = pd.DataFrame()
            
            # A股接口失败或为空，尝试 ETF 接口
            if df.empty:
                try:
                    print(f"  (尝试使用 ETF 历史接口获取 {code})")
                    df = ak.fund_etf_hist_em(symbol=code, period="daily", start_date="20190101", adjust="qfq")
                    if not df.empty:
                        df = df.rename(columns={'日期': 'date', '收盘': 'close'})
                except Exception:
                    df = pd.DataFrame()
        
        # --- A股指数 ---
        elif prefix in ['SZ', 'SH'] and stock_type == 'index':
            df = ak.stock_zh_index_daily(symbol=f"{prefix.lower()}{code}")
            if not df.empty:
                df = df.reset_index()
                df.columns = [c.lower() for c in df.columns]
        

        # --- 港股 ---
        elif prefix == 'HK' and stock_type == 'stock':
            df = ak.stock_hk_daily(symbol=code, adjust="qfq")
            if not df.empty:
                df = df.reset_index()
                df.columns = [c.lower() for c in df.columns]
        
        # --- 港股指数 ---
        elif prefix == 'HK' and stock_type == 'index':
            df = ak.stock_hk_index_daily_sina(symbol=code)
            if not df.empty:
                df = df.reset_index()
                df.columns = [c.lower() for c in df.columns]
        
        # --- 美股指数 ---
        elif prefix == 'NASDAQ' and stock_type == 'index':
            df = ak.index_us_stock_sina(symbol=code)
            if not df.empty:
                df = df.reset_index()
                df.columns = [c.lower() for c in df.columns]
        
        if df.empty:
            return None
        
        # 标准化日期列名
        if 'date' not in df.columns and 'trade_date' in df.columns:
            df = df.rename(columns={'trade_date': 'date'})
        
        # 筛选 2019 年以后
        df['date'] = pd.to_datetime(df['date'])
        df = df[df['date'] >= '2019-01-01']
        
        if df.empty:
            return None
        
        # 找最高价
        idx_max = df['close'].idxmax()
        max_row = df.loc[idx_max]
        
        return {
            'price': float(max_row['close']),
            'date': max_row['date'].strftime('%Y-%m-%d')
        }

    except Exception as e:
        print(f"  计算区间最高价失败: {e}")
        return None


def calculate_year_stats(symbol: str, stock_type: str, current_price) -> dict:
    """
    计算:
    1. 年初至今涨幅 (YTD): (Current - PrevYearClose) / PrevYearClose
    2. 今年最低点至今涨幅: (Current - YearLow) / YearLow
    """
    if current_price is None:
        return None

    try:
        current_year = date.today().year
        # 获取从去年年底开始的数据，以便找到去年的收盘价
        start_date_str = f"{current_year-1}1215" 
        
        df = pd.DataFrame()
        
        if ':' in symbol:
            prefix, code = symbol.split(':')
        else:
            prefix, code = "UNKNOWN", symbol

        # --- 获取历史数据 ---
        # 复用 calculate_high_since_2019 中的逻辑或简化调用
        if prefix in ['SZ', 'SH'] and stock_type == 'stock':
            try:
                df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start_date_str, adjust="qfq")
                if not df.empty:
                    df = df.rename(columns={'日期': 'date', '收盘': 'close', '最低': 'low'})
            except:
                # 尝试 ETF
                try:
                    df = ak.fund_etf_hist_em(symbol=code, period="daily", start_date=start_date_str, adjust="qfq")
                    if not df.empty:
                        df = df.rename(columns={'日期': 'date', '收盘': 'close', '最低': 'low'})
                except:
                    pass
        
        # 简化: 其他类型暂不支持复杂计算，或者通用处理
        elif prefix == 'HK' and stock_type == 'stock':
             try:
                df = ak.stock_hk_daily(symbol=code, adjust="qfq")
                if not df.empty:
                     df = df.reset_index()
                     df.columns = [c.lower() for c in df.columns] # date, close, low...
             except:
                 pass
        
        # 指数暂略，或者同理
        elif stock_type == 'index':
             # 逻辑类似，略作简化，假设指数用户更关注当前
             pass

        if df.empty or 'date' not in df.columns:
            return None
        
        # 处理日期
        df['date'] = pd.to_datetime(df['date'])
        
        # 1. 找去年收盘价 (Last close of Prev Year)
        prev_year_df = df[df['date'].dt.year == (current_year - 1)]
        prev_year_close = None
        if not prev_year_df.empty:
            prev_year_close = float(prev_year_df.iloc[-1]['close'])
        
        # 2. 找今年最低价
        this_year_df = df[df['date'].dt.year == current_year]
        year_low = None
        if not this_year_df.empty:
            year_low = float(this_year_df['low'].min())
        
        stats = {}
        
        # 计算 YTD
        if prev_year_close:
            stats['ytd_pct_chg'] = (float(current_price) - prev_year_close) / prev_year_close * 100
        
        # 计算最低点涨幅
        if year_low:
             stats['year_low_pct_chg'] = (float(current_price) - year_low) / year_low * 100
             
        return stats

    except Exception as e:
        print(f"  计算年度统计失败: {e}")
        return None


if __name__ == "__main__":
    fetch_and_store_daily_data()
