/**
 * 3+1+2 合法组合表 + 省份→选科模式映射 —— 都下沉到 config/subjects.json
 * 保留此模块只是为了兼容原引用路径；新代码请直接从 '@/config' 引入。
 */
export { combinations312 as validCombinations312, findCombination, inferSubjectMode } from '@/config'
export type { CombinationEntry } from '@/config'
