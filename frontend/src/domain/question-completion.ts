const followUpByAction: Record<string, string> = {
  plan: '这几种疏散方案各有什么风险，优先推荐哪一个？',
  missions: '当前应该先处理哪项任务，需要核对什么依据？',
  rollcall: '还有哪些居民没有完成清点，分别需要什么帮助？',
  indoor: '当前楼层哪条疏散通道受影响最大，居民可以怎么绕行？',
  households: '哪些住户还没确认收到通知，下一步该怎么联系？',
  report: '这次演练最值得改进的一项决策是什么？',
  branch: '如果从这个时刻换一种决策，会怎样影响演练结果？',
  replay: '这个历史时刻的关键证据和后续影响是什么？',
  command: '这条指令当前卡在哪个环节，如何核对执行条件？',
  knowledge: '刚才引用的资料在哪些条件下适用于本场演练？',
  events: '哪些事件最能支持刚才的判断？',
}

const topicPrompts = [
  { pattern: /封路|道路|通道|改道|路口|堵/, prompts: ['封路后哪些居民和任务需要改道？', '道路拥堵时，调整哪条路线最能缓解排队？'] },
  { pattern: /巡检|机器人|探测|隐患|遮挡|采样/, prompts: ['巡检车当前掌握了什么证据，还需要在哪些位置复核？', '这次探测为什么没有连续命中？'] },
  { pattern: /疏散|撤离|分流|护送|老人|接应/, prompts: ['疏散方案如何兼顾到达时间和烟气暴露？', '还需要为哪些重点居民安排接应或护送？'] },
  { pattern: /评分|复盘|报告|扣分|整改/, prompts: ['复盘时应该优先核对哪些事件和评分依据？', '本次演练有哪些可以复测的整改项？'] },
  { pattern: /厨房|楼层|烟气|房门/, prompts: ['楼层之间的烟气风险有什么区别，哪些通道需要核对？'] },
]

function normalize(value: string) {
  return value.normalize('NFKC').toLowerCase().replace(/[\s\p{P}]/gu, '')
}

export function questionCompletion(options: {
  draft: string; previousQuestions: string[]; focusQuestions: string[]; actionKinds: string[]; defaults: string[]
}) {
  const { draft, previousQuestions, focusQuestions, actionKinds, defaults } = options
  if (draft.includes('\n') || draft.length > 80) return null
  const previous = previousQuestions[previousQuestions.length - 1] ?? ''
  const topic = topicPrompts.filter(({ pattern }) => pattern.test(draft || previous)).flatMap(({ prompts }) => prompts)
  const history = new Set(previousQuestions.map(normalize))
  const actionPrompts = actionKinds.map(kind => followUpByAction[kind]).filter((value): value is string => Boolean(value))
  const candidates = new Set([...focusQuestions, ...topic, ...actionPrompts, ...defaults])
  const prefix = draft.normalize('NFKC').trimStart()
  if (prefix && !normalize(prefix)) return null
  for (const candidate of candidates) {
    if (history.has(normalize(candidate))) continue
    if (!prefix) return { question: candidate, suffix: candidate }
    const normalizedCandidate = candidate.normalize('NFKC')
    if (!normalizedCandidate.toLowerCase().startsWith(prefix.toLowerCase()) || normalizedCandidate.length <= prefix.length) continue
    const suffix = candidate.slice(prefix.length)
    if (normalize(suffix)) return { question: draft + suffix, suffix }
  }
  return null
}
