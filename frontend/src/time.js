// 날짜와 시간을 다루는 함수 모음. 확인 카드와 달력이 함께 쓴다.
// 날짜는 "2027-01-06", 시간은 "14:30"처럼 한국 시간 그대로의 글자로 주고받는다.

export const WEEKDAYS = [
  '일요일',
  '월요일',
  '화요일',
  '수요일',
  '목요일',
  '금요일',
  '토요일',
]

// 숫자를 정해진 자릿수의 글자로 바꾼다: 7 → "07"
function pad(number, length = 2) {
  return String(number).padStart(length, '0')
}

// "2027-01-06"을 Date로 바꾼다. new Date(글자)는 세계 표준시로 읽어 날짜가 밀릴 수 있어 쓰지 않는다
export function parseDay(value) {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year, month - 1, day)
}

// Date를 "2027-01-06"으로 바꾼다
export function toDayText(date) {
  return `${pad(date.getFullYear(), 4)}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

// count일 뒤의 날짜. 음수면 앞의 날짜
export function addDays(value, count) {
  const date = parseDay(value)
  date.setDate(date.getDate() + count)
  return toDayText(date)
}

// count달 뒤의 같은 날. 그 달에 없는 날이면 마지막 날로 한다: 1월 31일 → 2월 28일
export function addMonths(value, count) {
  const date = parseDay(value)
  const day = date.getDate()
  // 일을 0으로 두면 앞 달의 마지막 날이 된다
  const lastDay = new Date(date.getFullYear(), date.getMonth() + count + 1, 0)
  return toDayText(
    new Date(
      lastDay.getFullYear(),
      lastDay.getMonth(),
      Math.min(day, lastDay.getDate()),
    ),
  )
}

// 그 날이 들어 있는 주의 월요일
export function startOfWeek(value) {
  // getDay()는 일요일이 0이므로 월요일이 0이 되게 바꾼다
  return addDays(value, -((parseDay(value).getDay() + 6) % 7))
}

// "2027-01-06"을 "1월 6일"로 적는다
export function formatDay(value) {
  const date = parseDay(value)
  return `${date.getMonth() + 1}월 ${date.getDate()}일`
}

// "14:30"을 { half: '오후', clock: '2시 30분' }으로 나눈다
export function splitTime(value) {
  const hour = Number(value.slice(0, 2))
  const minute = Number(value.slice(3, 5))
  return {
    half: hour < 12 ? '오전' : '오후',
    clock: `${hour % 12 || 12}시${minute > 0 ? ` ${minute}분` : ''}`,
  }
}

// "오후 2시~3시"처럼 적는다. 오전과 오후가 다르면 양쪽에 모두 적는다
export function formatPeriod(startTime, endTime) {
  const start = splitTime(startTime)
  const startText = `${start.half} ${start.clock}`
  if (!endTime) {
    return startText
  }
  const end = splitTime(endTime)
  // 끝이 시작보다 빠르면 다음 날 끝나는 일정이다
  if (endTime < startTime) {
    return `${startText}~다음 날 ${end.half} ${end.clock}`
  }
  return end.half === start.half
    ? `${startText}~${end.clock}`
    : `${startText}~${end.half} ${end.clock}`
}

// "23:30"의 1시간 뒤는 "00:30"
export function oneHourLater(value) {
  return `${pad((Number(value.slice(0, 2)) + 1) % 24)}:${value.slice(3, 5)}`
}
