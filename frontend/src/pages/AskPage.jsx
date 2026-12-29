import { useLayoutEffect, useRef, useState } from 'react'

import { askQuestion } from '../api.js'
// 말풍선과 입력칸은 채팅 화면의 모양을 함께 쓴다
import './ChatPage.css'
import './AskPage.css'

// 서버가 돌려준 결과(result)의 이름표. 뜻은 docs/API_SPEC.md 7장에 있다
const RESULT_LABELS = {
  answered: '답변',
  sanitized: '가리고 답변',
  blocked: '차단',
  refused: '거절',
  not_found: '찾지 못함',
}

// AI의 말풍선: 기다리는 중, 실패, 답변 중 하나를 보여 준다
function Reply({ turn }) {
  if (turn.error) {
    return (
      <div className="chat-bubble ask-error" role="alert">
        {turn.error}
      </div>
    )
  }
  if (!turn.reply) {
    return (
      <div className="chat-bubble">
        문서를 찾아 답을 쓰고 있어요. 조금 걸릴 수 있어요.
      </div>
    )
  }
  const { result, answer, sources } = turn.reply
  return (
    <div className="chat-bubble">
      <span className={`ask-result ${result}`}>{RESULT_LABELS[result]}</span>
      <p>{answer}</p>
      {sources.length > 0 && (
        <div className="ask-sources">
          <h3>출처</h3>
          <ul>
            {sources.map((source, index) => (
              // 제목이 같은 문서가 있을 수 있어 순서로 구분한다
              <li key={index}>{source.title}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

// AI 질문 화면: 사내 문서에 대해 묻고 답과 출처를 본다.
// 주고받은 대화(turns)는 다른 메뉴에 다녀와도 남도록 AppLayout이 갖고 있다
export default function AskPage({ user, turns, setTurns, onExpired }) {
  const [draft, setDraft] = useState('')
  const listRef = useRef(null)

  const question = draft.trim()
  const lastTurn = turns.at(-1)
  const asking = lastTurn !== undefined && !lastTurn.reply && !lastTurn.error
  const canAsk = question !== '' && !asking

  // 질문이나 답이 더해지면 맨 아래로 내려간다
  useLayoutEffect(() => {
    listRef.current.scrollTop = listRef.current.scrollHeight
  }, [turns])

  async function handleSubmit(event) {
    event.preventDefault()
    if (!canAsk) {
      return
    }
    setTurns((current) => [...current, { question }])
    setDraft('')

    // 한 번에 하나씩만 물으므로 답은 항상 마지막 질문의 것이다
    const finish = (result) =>
      setTurns((current) => [...current.slice(0, -1), { question, ...result }])
    try {
      finish({ reply: await askQuestion(question) })
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      finish({ error: error.message })
      // 그사이 새로 쓴 글이 없으면 질문을 되돌려 다시 물어볼 수 있게 한다
      setDraft((current) => current || question)
    }
  }

  function handleKeyDown(event) {
    // Enter는 질문하기, Shift+Enter는 줄바꿈. 한글을 조합하는 중의 Enter는 넘긴다
    if (
      event.key === 'Enter' &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      handleSubmit(event)
    }
  }

  return (
    <div className="chat">
      <section className="chat-room">
        <div className="chat-room-title">
          <h2>AI 질문</h2>
          <span className="ask-level">
            {user.max_security_level > 0
              ? `나는 ${user.max_security_level}등급 문서까지 볼 수 있어요.`
              : '볼 수 있는 문서가 없는 계정이에요.'}
          </span>
        </div>

        <div className="chat-messages" role="log" ref={listRef}>
          {turns.length === 0 && (
            <p>
              사내 문서에서 궁금한 것을 물어보세요. 앞의 대화는 기억하지 않으니
              질문마다 필요한 내용을 모두 써 주세요.
            </p>
          )}
          {turns.map((turn, index) => (
            // 질문은 뒤에만 더해지므로 순서로 구분한다
            <div key={index} className="ask-turn">
              <article className="chat-message mine">
                <p className="chat-bubble">{turn.question}</p>
              </article>
              <article className="chat-message">
                <p className="chat-meta">AI</p>
                <Reply turn={turn} />
              </article>
            </div>
          ))}
        </div>

        <form className="chat-form" onSubmit={handleSubmit}>
          <label>
            질문
            <textarea
              placeholder="질문을 써 주세요."
              rows={2}
              maxLength={1000}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={handleKeyDown}
            />
          </label>
          <button type="submit" className="chat-send" disabled={!canAsk}>
            질문하기
          </button>
        </form>
      </section>
    </div>
  )
}
