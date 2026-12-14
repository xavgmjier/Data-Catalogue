// A faithful TypeScript port of the backend's keyword curation, so the mock
// database curates exactly like the real API: the same topic rules, the same
// PII and frequency tags, and the same first-sentence summary.

const MAX_TOPIC_TAGS = 3
const MIN_TOPIC_TAGS = 2
const MIN_FALLBACK_WORD_LENGTH = 3
const MAX_SUMMARY_LENGTH = 160
const SUMMARY_CUT_POSITION = 157

const TOPIC_RULES: [RegExp, string[]][] = [
  [/\b(trades?|traded|trading)\b/i, ['trading', 'finance']],
  [/\b(settles?|settled|settlements?)\b/i, ['settlements']],
  [/\b(counterparty|counterparties)\b/i, ['counterparties']],
  [/\b(positions?)\b/i, ['positions']],
  [/\b(portfolios?|holdings?)\b/i, ['portfolio']],
  [/\b(instruments?|security|securities|equity|equities|bonds?)\b/i, ['securities']],
  [/\b(risks?)\b/i, ['risk']],
  [/\b(payments?|remittances?)\b/i, ['payments', 'finance']],
  [/\b(transactions?)\b/i, ['finance', 'transactions']],
  [/\b(invoices?|billing)\b/i, ['billing', 'finance']],
  [/\b(ledgers?|accounting|journals?)\b/i, ['accounting', 'finance']],
  [/\b(prices?|pricing|quotes?)\b/i, ['pricing', 'markets']],
  [/\b(markets?)\b/i, ['markets']],
  [/\b(compliance|regulat\w*|kyc|aml)\b/i, ['compliance']],
  [/\b(audits?|auditing)\b/i, ['audit', 'compliance']],
  [/\b(employees?|staff|headcount|payroll)\b/i, ['HR', 'employees']],
  [/\b(inventory|stock|skus?)\b/i, ['inventory']],
  [/\b(warehouses?)\b/i, ['warehouse', 'operations']],
  [/\b(shipments?|logistics|delivery|deliveries)\b/i, ['logistics', 'operations']],
  [/\b(suppliers?|vendors?|procurement)\b/i, ['procurement']],
  [/\b(sales|revenue|orders?)\b/i, ['sales']],
  [/\b(marketing|campaigns?)\b/i, ['marketing']],
  [/\b(logs?|telemetry|metrics|events?)\b/i, ['telemetry']],
  [/\b(tickets?|support)\b/i, ['support']],
  [/\b(surveys?|feedback)\b/i, ['feedback']],
]

const PII_PATTERN =
  /\b(customer|customers|employee|employees|staff|email|emails|phone|address|addresses|date of birth|dob|salary|salaries|passport|personal)\b/i

const FREQUENCY_TAGS = ['hourly', 'daily', 'weekly', 'monthly', 'quarterly']
const FREQUENCY_PATTERNS: [RegExp, string][] = FREQUENCY_TAGS.map((tag) => [
  new RegExp(`\\b${tag}\\b`, 'i'),
  tag,
])

const STOP_WORDS = new Set([
  'the',
  'and',
  'for',
  'with',
  'data',
  'dataset',
  'datasets',
  'file',
  'files',
  'table',
  'tables',
  'list',
  'records',
  'export',
  'feed',
])

const SENTENCE_ENDS = '.!?'
const ABBREVIATIONS = ['e.g.', 'i.e.', 'etc.', 'vs.']

export const curate = (name: string, description: string): [string[], string] => {
  const searchText = `${name} ${description}`
  const tags = topicTags(searchText, name)
  if (PII_PATTERN.test(searchText)) {
    appendUnique(tags, 'PII')
  }
  const frequency = frequencyTag(searchText)
  if (frequency !== null) {
    appendUnique(tags, frequency)
  }
  return [tags, summarise(name, description)]
}

const topicTags = (searchText: string, name: string): string[] => {
  const tags: string[] = []
  for (const [pattern, ruleTags] of TOPIC_RULES) {
    if (pattern.test(searchText)) {
      for (const tag of ruleTags) {
        appendUnique(tags, tag)
      }
    }
  }
  if (tags.length >= MIN_TOPIC_TAGS) {
    return tags.slice(0, MAX_TOPIC_TAGS)
  }
  for (const word of name.split(/\s+/)) {
    const candidate = word.toLowerCase()
    if (
      candidate.length >= MIN_FALLBACK_WORD_LENGTH &&
      /^[a-z0-9]+$/.test(candidate) &&
      !STOP_WORDS.has(candidate) &&
      !tags.some((tag) => tag.toLowerCase() === candidate)
    ) {
      tags.push(candidate)
      if (tags.length === MIN_TOPIC_TAGS) {
        break
      }
    }
  }
  return tags
}

const frequencyTag = (searchText: string): string | null => {
  for (const [pattern, tag] of FREQUENCY_PATTERNS) {
    if (pattern.test(searchText)) {
      return tag
    }
  }
  return null
}

const appendUnique = (tags: string[], tag: string) => {
  if (!tags.some((existing) => existing.toLowerCase() === tag.toLowerCase())) {
    tags.push(tag)
  }
}

const summarise = (name: string, description: string): string => {
  let sentence = firstSentence(normaliseSpacing(description))
  if (sentence === '') {
    sentence = normaliseSpacing(name)
  }
  let summary = sentence === '' ? '' : `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}`
  summary = `${stripTrailingPunctuation(summary)}.`
  if (summary.length > MAX_SUMMARY_LENGTH) {
    summary = `${stripTrailingPunctuation(cutAtWordBoundary(summary))}...`
  }
  return summary
}

const normaliseSpacing = (text: string): string => text.trim().split(/\s+/).join(' ')

const firstSentence = (text: string): string => {
  for (let index = 0; index < text.length; index += 1) {
    if (SENTENCE_ENDS.includes(text[index]) && endsSentence(text, index)) {
      return text.slice(0, index + 1)
    }
  }
  return text
}

const endsSentence = (text: string, index: number): boolean => {
  if (index + 1 < text.length && !/\s/.test(text[index + 1])) {
    return false
  }
  const head = text.slice(0, index + 1).toLowerCase()
  return !ABBREVIATIONS.some((abbreviation) => head.endsWith(abbreviation))
}

const cutAtWordBoundary = (text: string): string => {
  let head = text.slice(0, SUMMARY_CUT_POSITION)
  const cut = head.lastIndexOf(' ')
  if (cut !== -1) {
    head = head.slice(0, cut)
  }
  return head
}

const stripTrailingPunctuation = (text: string): string => text.replace(/[\s\p{P}]+$/u, '')
