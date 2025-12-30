from db_client import get_db_client

def seed_monitoring_data():
    """
    向 stocks_monitoring 表中填充初始测试数据。
    """
    supabase = get_db_client()
    
    # 初始测试标的列表
    # 类型: 'index' (指数) 或 'stock' (个股)
    initial_stocks = [
        # 大盘指数
        {"symbol": "HK:HSTECH", "name": "恒生科技指数", "type": "index"},
        {"symbol": "NASDAQ:.NDX", "name": "纳斯达克100", "type": "index"},
        
        # 个股
        {"symbol": "SZ:300433", "name": "蓝思科技", "type": "stock"},
        {"symbol": "HK:09992", "name": "泡泡玛特", "type": "stock"},
    ]

    print("开始填充初始监控数据...")

    for stock in initial_stocks:
        try:
            #以此为唯一键 upsert
            data = stock.copy()
            # 简单的 upsert 逻辑，如果存在则更新名字和类型，保留 ref_high_*
            # Supabase upsert 默认会更新冲突的行
            response = supabase.table("stocks_monitoring").upsert(data).execute()
            print(f"成功处理: {stock['symbol']} - {stock['name']}")
        except Exception as e:
            print(f"处理 {stock['symbol']} 时出错: {e}")

    print("种子数据填充完成。")

if __name__ == "__main__":
    seed_monitoring_data()
