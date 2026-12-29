// Fixed, user-selected strategic preferences for a visibly identified AI opponent.
export const STYLES=Object.freeze([
 Object.freeze({id:'balanced',label:'Balanced',uci:'Balanced',description:'Original evaluation and original reference calibration.',calibrated:true}),
 Object.freeze({id:'activity',label:'Piece activity',uci:'Activity',description:'Emphasizes developed pieces, centralization and open lines for bishops and rooks.',calibrated:false}),
 Object.freeze({id:'structure',label:'Pawn structure',uci:'Structure',description:'Emphasizes connected pawns, passed pawns and avoiding doubled or isolated pawns.',calibrated:false})
]);
export const getStyle=id=>STYLES.find(s=>s.id===id)||null;
