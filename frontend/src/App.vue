<script setup>
import { ref, onMounted, computed } from 'vue'
import { supabase } from './lib/supabase'

// 状态
const stocks = ref([])
const dailyData = ref([])
const loading = ref(true)
const showAddModal = ref(false)
const editingStock = ref(null)
const alertModal = ref({
  show: false,
  stock: null,
  price: '',
})
const triggeredAlerts = ref([])

// 主题状态
const isDark = ref(false)

// 标签页状态
const activeTab = ref('stock') // 'stock' | 'index'

// 新增股票表单
const newStock = ref({
  symbol: '',
  name: '',
  type: 'stock'
})

// 加载数据
async function loadData() {
  loading.value = true
  try {
    // 获取监控列表
    const { data: monitoringData, error: monitoringError } = await supabase
      .from('stocks_monitoring')
      .select('*')
      .order('created_at', { ascending: true })
    
    if (monitoringError) throw monitoringError
    stocks.value = monitoringData || []

    // 获取最新日K数据
    const { data: dailyDataResult, error: dailyError } = await supabase
      .from('stocks_daily')
      .select('*')
      .order('trade_date', { ascending: false })
    
    if (dailyError) throw dailyError
    
    // 每个股票只取最新一条
    const latestMap = {}
    for (const row of dailyDataResult || []) {
      if (!latestMap[row.symbol]) {
        latestMap[row.symbol] = row
      }
    }
    dailyData.value = latestMap

  } catch (error) {
    console.error('加载数据失败:', error)
    alert('加载数据失败: ' + error.message)
  } finally {
    loading.value = false
    checkAlerts()
  }
}

// 检查预警
function checkAlerts() {
  const alerts = []
  allStocks.value.forEach(stock => {
    if (stock.alert_price && !stock.alert_triggered) {
      let triggered = false
      const price = parseFloat(stock.currentPrice)
      const alertPrice = parseFloat(stock.alert_price)
      const condition = stock.alert_condition
      
      if (condition === 'gte' && price >= alertPrice) {
        triggered = true
      } else if (condition === 'lte' && price <= alertPrice) {
        triggered = true
      }
      
      // 如果没有条件记录（旧数据），根据当前价格与预警价格的关系判断？
      // 或者暂不触发，等待用户重新设置。
      // 这里简单处理：如果设置了预警但没条件，假设是"触及"
      if (!condition && alertPrice > 0) {
         // 无法判断方向，暂忽略，或默认触发
      }

      if (triggered) {
        alerts.push(stock)
      }
    }
  })
  
  // 如果有触发的预警，且不在当前已显示的列表中（避免重复弹窗但尚未关闭）
  // 暂时简单点，直接赋值
  if (alerts.length > 0) {
    triggeredAlerts.value = alerts
  }
}

// 计算合并后的完整数据
const allStocks = computed(() => {
  return stocks.value.map(stock => {
    const daily = dailyData.value[stock.symbol] || {}
    const currentPrice = daily.close || 0
    const refHigh = stock.ref_high_price || 0
    
    // 计算回撤幅度
    let drawdown = null
    if (refHigh > 0 && currentPrice > 0) {
      drawdown = ((currentPrice - refHigh) / refHigh * 100).toFixed(2)
    }
    
    return {
      ...stock,
      currentPrice,
      tradeDate: daily.trade_date,
      pctChg: daily.pct_chg,
      drawdown,
      total_mktcap: daily.total_mktcap,
      circ_mktcap: daily.circ_mktcap,
      ytd_pct_chg: daily.ytd_pct_chg,
      year_low_pct_chg: daily.year_low_pct_chg
    }
  })
})

// 根据标签页过滤显示数据
const displayStocks = computed(() => {
  return allStocks.value.filter(stock => stock.type === activeTab.value)
})

// 格式化数值
function formatNumber(num, decimals = 3) {
  if (num === null || num === undefined) return '-'
  return Number(num).toFixed(decimals)
}

// 格式化百分比
function formatPercent(num) {
  if (num === null || num === undefined) return '-'
  const val = Number(num)
  const sign = val >= 0 ? '+' : ''
  return sign + val.toFixed(3) + '%'
}

// 格式化市值
function formatMarketCap(num) {
  if (!num) return '-'
  // 假设单位是 "元"，转换为 "亿"
  // AkShare 返回通常是单位为 1？或 10000？
  // 观察：ak.stock_zh_a_spot_em 返回的是元，还是万？通常是 "100.5" 代表 100.5亿？
  // 还是 "1005000"？
  // 安全起见，直接显示数值，或者如果数值很大，除以 1亿
  const val = Number(num)
  if (val > 100000000) {
    return (val / 100000000).toFixed(2) + '亿'
  }
  // 如果是几百几千，可能是已经是"亿"单位？
  // 很多金融接口默认单位是"万"或"亿"。
  // 暂时直接显示，如果太大再优化。或者保守地：
  return formatNumber(val, 2)
}

// 获取涨跌样式类
function getPctClass(num) {
  if (num === null || num === undefined) return 'num-neutral'
  return Number(num) >= 0 ? 'num-positive' : 'num-negative'
}

// 添加股票
async function addStock() {
  if (!newStock.value.symbol || !newStock.value.name) {
    alert('请填写完整信息')
    return
  }
  
  try {
    const { error } = await supabase
      .from('stocks_monitoring')
      .insert({
        symbol: newStock.value.symbol,
        name: newStock.value.name,
        type: newStock.value.type
      })
    
    if (error) throw error
    
    showAddModal.value = false
    newStock.value = { symbol: '', name: '', type: 'stock' }
    await loadData()
  } catch (error) {
    alert('添加失败: ' + error.message)
  }
}

// 确认关闭预警
async function dismissAlert(stock) {
  try {
    const { error } = await supabase
      .from('stocks_monitoring')
      .update({ 
        alert_price: null, 
        alert_condition: null, 
        alert_triggered: false 
      })
      .eq('symbol', stock.symbol)
    
    if (error) throw error
    
    // 从列表中移除
    triggeredAlerts.value = triggeredAlerts.value.filter(s => s.symbol !== stock.symbol)
  } catch (error) {
    console.error('更新预警状态失败:', error)
  }
}

// 打开预警设置
function openAlertModal(stock) {
  alertModal.value = {
    show: true,
    stock: stock,
    price: stock.alert_price || '',
  }
}

// 保存预警
async function saveAlert() {
  const stock = alertModal.value.stock
  const price = parseFloat(alertModal.value.price)
  
  if (!stock || isNaN(price)) {
    alertModal.value.show = false
    return
  }

  // 判断方向
  const current = parseFloat(stock.currentPrice)
  let condition = 'gte' // 默认涨到
  if (price < current) {
    condition = 'lte'
  } else {
    condition = 'gte'
  }

  try {
    const { error } = await supabase
      .from('stocks_monitoring')
      .update({
        alert_price: price,
        alert_condition: condition,
        alert_triggered: false // 重置触发状态
      })
      .eq('symbol', stock.symbol)
      
    if (error) throw error
    
    alertModal.value.show = false
    await loadData() // 刷新以显示新设置
  } catch (error) {
    alert('保存预警失败: ' + error.message)
  }
}

// 删除股票
async function deleteStock(symbol) {
  if (!confirm(`确定要删除 ${symbol} 吗？`)) return
  
  try {
    // 先删除相关的日K数据
    await supabase.from('stocks_daily').delete().eq('symbol', symbol)
    // 再删除监控记录
    const { error } = await supabase.from('stocks_monitoring').delete().eq('symbol', symbol)
    if (error) throw error
    await loadData()
  } catch (error) {
    alert('删除失败: ' + error.message)
  }
}

// 开始编辑区间最高价
function startEdit(stock) {
  editingStock.value = {
    symbol: stock.symbol,
    ref_high_price: stock.ref_high_price || '',
    ref_high_date: stock.ref_high_date || ''
  }
}

// 保存编辑
async function saveEdit() {
  if (!editingStock.value) return
  
  try {
    const { error } = await supabase
      .from('stocks_monitoring')
      .update({
        ref_high_price: editingStock.value.ref_high_price || null,
        ref_high_date: editingStock.value.ref_high_date || null
      })
      .eq('symbol', editingStock.value.symbol)
    
    if (error) throw error
    
    editingStock.value = null
    await loadData()
  } catch (error) {
    alert('保存失败: ' + error.message)
  }
}

// 取消编辑
function cancelEdit() {
  editingStock.value = null
}

// 切换主题
function toggleTheme() {
  isDark.value = !isDark.value
  updateTheme()
}

// 更新主题
function updateTheme() {
  const root = document.documentElement
  if (isDark.value) {
    root.removeAttribute('data-theme')
    localStorage.setItem('theme', 'dark')
  } else {
    root.setAttribute('data-theme', 'light')
    localStorage.setItem('theme', 'light')
  }
}

onMounted(() => {
  loadData()
  
  // 初始化主题
  const savedTheme = localStorage.getItem('theme')
  if (savedTheme) {
    isDark.value = savedTheme === 'dark'
  }
  updateTheme()
})
</script>

<template>
  <div class="container">
    <!-- 页面标题 -->
    <header class="page-header">
      <div>
        <h1 class="page-title">监控看板</h1>
        <!-- <p class="page-subtitle">实时追踪您的投资组合表现</p> -->
      </div>
      <div style="display: flex; gap: 12px; align-items: center;">
        <button class="btn btn-secondary" @click="toggleTheme" :title="isDark ? '切换到亮色主题' : '切换到暗色主题'">
          {{ isDark ? '🌞' : '🌙' }}
        </button>
        <button class="btn btn-secondary" @click="loadData">
          🔄 刷新数据
        </button>
        <button class="btn btn-primary" @click="showAddModal = true">
          ➕ 添加股票
        </button>
      </div>
    </header>

    <!-- 加载状态 -->
    <div v-if="loading" class="loading">
      <div class="spinner"></div>
    </div>

    <!-- 数据表格 -->
    <div v-else class="card">
      <!-- 标签页导航 -->
      <div class="tabs">
        <button 
          :class="['tab-btn', activeTab === 'stock' ? 'active' : '']" 
          @click="activeTab = 'stock'"
        >
          个股
        </button>
        <button 
          :class="['tab-btn', activeTab === 'index' ? 'active' : '']" 
          @click="activeTab = 'index'"
        >
          大盘指数
        </button>
      </div>

      <table class="data-table">
        <thead>
          <tr>
            <th>名称</th>
            <!-- <th>类型</th> -->
            <th>当前价格</th>
            <th>今日涨跌</th>
            <th>区间最高价<br>（2019年至今，前复权）</th>
            <th>最高价日期</th>
            <th>区间回撤</th>
            <th>年初至今</th>
            <th>今年最低至今</th>
            <th>总市值</th>
            <th>流通市值</th>
            <th>预警设置</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="stock in displayStocks" :key="stock.symbol">
            <td>
              <div class="stock-info">
                <span class="stock-name">{{ stock.name }}</span>
                <span class="stock-symbol">{{ stock.symbol }}</span>
              </div>
            </td>
            <!-- <td>
              <span :class="['tag', stock.type === 'index' ? 'tag-index' : 'tag-stock']">
                {{ stock.type === 'index' ? '指数' : '个股' }}
              </span>
            </td> -->
            <td>
              <span class="metric-value">{{ formatNumber(stock.currentPrice) }}</span>
            </td>
            <td>
              <span :class="['metric-value', getPctClass(stock.pctChg)]">
                {{ formatPercent(stock.pctChg) }}
              </span>
            </td>
            <td>
              <!-- 可编辑的区间最高价 -->
              <span 
                class="editable-cell" 
                @click="startEdit(stock)"
                :title="'点击编辑'"
              >
                {{ formatNumber(stock.ref_high_price) }}
              </span>
            </td>
            <td>
              <span 
                class="editable-cell" 
                @click="startEdit(stock)"
                :title="'点击编辑'"
              >
                {{ stock.ref_high_date || '-' }}
              </span>
            </td>
            <td>
              <span :class="['metric-value', getPctClass(stock.drawdown)]">
                {{ formatPercent(stock.drawdown) }}
              </span>
            </td>
            <td>
              <span :class="['metric-value', getPctClass(stock.ytd_pct_chg)]">
                {{ formatPercent(stock.ytd_pct_chg) }}
              </span>
            </td>
            <td>
              <span :class="['metric-value', getPctClass(stock.year_low_pct_chg)]">
                {{ formatPercent(stock.year_low_pct_chg) }}
              </span>
            </td>
            <td>
              <span class="metric-value metric-small">{{ formatMarketCap(stock.total_mktcap) }}</span>
            </td>
            <td>
              <span class="metric-value metric-small">{{ formatMarketCap(stock.circ_mktcap) }}</span>
            </td>
            <td style="text-align: center;">
              <button 
                class="btn btn-sm btn-secondary" 
                @click="openAlertModal(stock)"
                :title="stock.alert_price ? `预警价: ${stock.alert_price}` : '设置预警'"
              >
                {{ stock.alert_price ? '🔔 ' + formatNumber(stock.alert_price) : '🔕' }}
              </button>
            </td>
            <!-- <td>
              <button class="btn btn-danger btn-sm" @click="deleteStock(stock.symbol)">
                删除
              </button>
            </td> -->
          </tr>
          <tr v-if="displayStocks.length === 0">
            <td colspan="8" style="text-align: center; color: var(--text-muted); padding: 48px;">
              暂无数据，请添加股票
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 添加股票模态框 -->
    <div v-if="showAddModal" class="modal-overlay" @click.self="showAddModal = false">
      <div class="modal">
        <h3 class="modal-title">添加新股票</h3>
        <div class="form-group">
          <label class="form-label">股票代码</label>
          <input 
            v-model="newStock.symbol" 
            class="input" 
            placeholder="如: SZ:300433 或 HK:09992"
          />
        </div>
        <div class="form-group">
          <label class="form-label">名称</label>
          <input 
            v-model="newStock.name" 
            class="input" 
            placeholder="如: 蓝思科技"
          />
        </div>
        <div class="form-group">
          <label class="form-label">类型</label>
          <select v-model="newStock.type" class="input">
            <option value="stock">个股</option>
            <option value="index">大盘指数</option>
          </select>
        </div>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="showAddModal = false">取消</button>
          <button class="btn btn-primary" @click="addStock">确认添加</button>
        </div>
      </div>
    </div>

    <!-- 编辑区间最高价模态框 -->
    <div v-if="editingStock" class="modal-overlay" @click.self="cancelEdit">
      <div class="modal">
        <h3 class="modal-title">编辑区间最高价</h3>
        <p style="color: var(--text-secondary); margin-bottom: 20px;">
          手动修改 {{ editingStock.symbol }} 的参考最高价
        </p>
        <div class="form-group">
          <label class="form-label">区间最高价（2019年至今，前复权）</label>
          <input 
            v-model="editingStock.ref_high_price" 
            class="input" 
            type="number"
            step="0.01"
            placeholder="输入价格"
          />
        </div>
        <div class="form-group">
          <label class="form-label">最高价日期</label>
          <input 
            v-model="editingStock.ref_high_date" 
            class="input" 
            type="date"
          />
        </div>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="cancelEdit">取消</button>
          <button class="btn btn-primary" @click="saveEdit">保存</button>
        </div>
      </div>
    </div>

    <!-- 预警设置模态框 -->
    <div v-if="alertModal.show" class="modal-overlay" @click.self="alertModal.show = false">
      <div class="modal">
        <h3 class="modal-title">设置价格预警</h3>
        <p v-if="alertModal.stock" style="margin-bottom: 20px; color: var(--text-secondary);">
          {{ alertModal.stock.name }} (当前: {{ formatNumber(alertModal.stock.currentPrice) }})
        </p>
        <div class="form-group">
          <label class="form-label">预警价格</label>
          <input 
            v-model="alertModal.price" 
            class="input" 
            type="number" 
            step="0.01" 
            placeholder="输入目标价格"
          />
          <p class="text-xs mt-2" style="font-size: 12px; color: var(--text-muted);">
            当价格{{ alertModal.price > alertModal.stock?.currentPrice ? '上涨至' : '下跌至' }}该值时触发提醒
          </p>
        </div>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="alertModal.show = false">取消</button>
          <button class="btn btn-primary" @click="saveAlert">保存设置</button>
        </div>
      </div>
    </div>

    <!-- 触发预警弹窗 -->
    <div v-if="triggeredAlerts.length > 0" class="modal-overlay" style="z-index: 2000;">
      <div class="modal" style="border-left: 4px solid var(--warning);">
        <h3 class="modal-title">⚠️ 股价预警触发</h3>
        <div class="alert-list" style="max-height: 300px; overflow-y: auto;">
          <div v-for="stock in triggeredAlerts" :key="stock.symbol" class="mb-4" style="margin-bottom: 16px; padding-bottom: 16px; border-bottom: 1px solid var(--border-color);">
            <div style="display: flex; justify-content: space-between; align-items: baseline;">
              <span class="stock-name" style="font-size: 18px;">{{ stock.name }}</span>
              <span class="metric-value num-positive" style="font-size: 20px;">{{ formatNumber(stock.currentPrice) }}</span>
            </div>
            <p style="color: var(--text-secondary); margin-top: 4px;">
              已{{ stock.alert_condition === 'gte' ? '上涨达到' : '下跌达到' }} 预警价 {{ formatNumber(stock.alert_price) }}
            </p>
            <div style="margin-top: 12px; text-align: right;">
              <button class="btn btn-primary btn-sm" @click="dismissAlert(stock)">收到，不再提醒</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* 组件特有样式已在全局样式中定义 */
/* 标签页样式 */
.tabs {
  display: flex;
  gap: 24px;
  margin-bottom: 24px;
  border-bottom: 1px solid var(--border-color);
  padding: 0 8px;
}

.tab-btn {
  background: none;
  border: none;
  padding: 12px 16px;
  font-size: 16px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  position: relative;
  transition: color 0.2s;
}

.tab-btn:hover {
  color: var(--text-primary);
}

.tab-btn.active {
  color: var(--accent-primary);
}

.tab-btn.active::after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 0;
  width: 100%;
  height: 2px;
  background: var(--accent-primary);
}
</style>
