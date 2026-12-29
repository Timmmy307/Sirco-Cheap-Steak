// Postgame review based on actual legal game states, not fabricated move labels.
const pieceNames={p:'pawn',n:'knight',b:'bishop',r:'rook',q:'queen',k:'king'};
function squares(fen){
 const map={};
 if(typeof fen!=='string')return map;
 const ranks=fen.split(' ')[0].split('/');
 for(let i=0;i<8;i++){let f=0;for(const c of ranks[i]||''){if(/[1-8]/.test(c))f+=Number(c);else map['abcdefgh'[f++]+(8-i)]=c;}}
 return map;
}
export function eventFor(before,after,move,check){
 const pre=squares(before);const from=move.slice(0,2),to=move.slice(2,4);
 const piece=pre[from]?.toLowerCase();const captured=pre[to]?.toLowerCase();
 const labels=[];
 if(captured)labels.push('Captured '+pieceNames[captured]);
 else if(piece==='p'&&from[0]!==to[0])labels.push('En passant capture');
 if(piece==='k'&&Math.abs(from.charCodeAt(0)-to.charCodeAt(0))===2)labels.push('Castled');
 if(move.length===5)labels.push('Promoted to '+pieceNames[move[4]]);
 if(check)labels.push('Gave check');
 if(!labels.length&&piece)labels.push('Moved '+pieceNames[piece]);
 return labels;
}
export function postgameReview(m){
 if(m.status!=='completed')throw new Error('Review only available after the match');
 const rows=m.moveLog.map(row=>({ply:row.ply,side:row.side,move:row.move,
  fen:row.positionAfter??null,events:row.events??[],actualTurnMs:row.actualTurnMs,
  clockLeftMs:row.remainingMs,calculationMs:row.search?.actualSearchResponseMs??null,
  presentationMs:row.search?.presentationPacing?.actualWaitMs??null,
  searchDepth:row.search?.depth??null,recordedScoreCp:row.search?.scoreCp??null,
  recordedMateIn:row.search?.mateIn??null}));
 const ai=rows.filter(r=>r.calculationMs!==null);
 return {matchId:m.id,botName:m.bot.name,isBot:true,style:m.bot.style??'balanced',result:m.result,reason:m.reason,
  plies:rows.length,positionsAvailable:rows.every(r=>r.fen!==null),rows,
  summary:{aiMoves:ai.length,meanAiTurnMs:ai.length?ai.reduce((n,r)=>n+r.actualTurnMs,0)/ai.length:null,
  checks:rows.filter(r=>r.events.includes('Gave check')).length,
  captures:rows.filter(r=>r.events.some(e=>e.startsWith('Captured ')||e==='En passant capture')).length},
  note:'Events come from legal board states. Recorded search scores are that engine’s own estimates, not independent move-quality grades.'};
}
