// Match the opt-in records returned by app.services.presentation.
const sampleNames = /实训验收|实跑验收|UI 自动验收|流程验收|图册交互验收|完整任务与智能体实跑|完整决策验收/

export function trainingExample(name: string) {
  return sampleNames.test(name)
}

export function defaultScene<T extends { name:string }>(scenes: T[]) {
  return scenes.find(scene => !trainingExample(scene.name)) ?? scenes[0]
}
