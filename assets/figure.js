// 운동하는 사람 그림. 쓰는 법: <svg ...><g class=fig data-pose=walk data-x=300 data-y=500 data-s=1.5 data-flip=1 data-mouth=sing></g></svg>
// (x, y)는 발이 닿는 곳, s=1이면 키 약 315px. pose: walk, brisk, run, stand, stretch. mouth: sing, talk, gasp
(() => {
  const P = { // 엉덩이, 목, 머리, [무릎, 발]x2, [팔꿈치, 손]x2 (앞쪽 팔다리가 먼저)
    walk: [[0,-140],[6,-238],[12,-284],[[24,-76],[42,-8]],[[-6,-74],[-46,-12]],[[34,-186],[54,-146]],[[-30,-186],[-42,-142]]],
    brisk: [[0,-142],[18,-238],[28,-283],[[44,-88],[60,-8]],[[-18,-78],[-72,-20]],[[48,-184],[84,-206]],[[-26,-196],[-34,-146]]],
    run: [[0,-150],[34,-240],[50,-283],[[66,-134],[46,-66]],[[-12,-80],[-58,-10]],[[62,-184],[98,-216]],[[-24,-212],[-46,-164]]],
    stand: [[0,-142],[0,-240],[2,-286],[[10,-74],[12,-8]],[[-10,-74],[-14,-8]],[[22,-190],[20,-140]],[[-20,-190],[-22,-140]]],
    stretch: [[0,-142],[-6,-240],[-10,-286],[[36,-80],[62,-8]],[[-24,-76],[-52,-10]],[[30,-296],[-14,-342]],[[-34,-200],[-10,-156]]],
  };
  const INK = '#17130f', SKIN = '#fff', RED = '#dd4035';
  document.querySelectorAll('.fig').forEach(g => {
    const d = g.dataset, [hip, neck, head, l1, l2, a1, a2] = P[d.pose || 'stand'], top = d.top || RED;
    const line = (pts, w, c) => `<polyline points="${pts.map(p => p.join()).join(' ')}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
    const limb = (pts, w, c) => line(pts, w + 12, INK) + line(pts, w, c);
    const shoe = ([x, y]) => limb([[x - 4, y], [x + 18, y + 1]], 15, top);
    const sh = [neck[0] * .94, neck[1] + 14], mid = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    const leg = l => limb([hip, ...l], 23, SKIN) + limb([hip, mid(hip, l[0], .72)], 29, INK) + shoe(l[1]);
    const m = { sing: `<ellipse cx="${head[0] + 20}" cy="${head[1] + 13}" rx="7" ry="9" fill="${INK}"/>`,
      talk: `<path d="M${head[0] + 11} ${head[1] + 12}q8 7 15 0" stroke="${INK}" stroke-width="5" fill="none" stroke-linecap="round"/>`,
      gasp: `<ellipse cx="${head[0] + 20}" cy="${head[1] + 14}" rx="9" ry="6" fill="${INK}"/><path d="M${head[0] - 44} ${head[1] - 20}l-20 -8M${head[0] - 46} ${head[1] + 6}l-22 2" stroke="${SKIN}" stroke-width="9" stroke-linecap="round"/>` }[d.mouth || 'talk'];
    g.setAttribute('transform', `translate(${d.x},${d.y}) scale(${(d.flip ? -1 : 1) * d.s},${d.s})`);
    g.innerHTML = limb([sh, ...a2], 19, SKIN) + leg(l2) + leg(l1) + limb([sh, hip], 46, top)
      + `<circle cx="${head[0]}" cy="${head[1]}" r="33" fill="${SKIN}" stroke="${INK}" stroke-width="6"/>`
      + `<path d="M${head[0] - 32} ${head[1] - 8}A33 33 0 0 1 ${head[0] + 27} ${head[1] - 19}Z" fill="${INK}"/>`
      + `<circle cx="${head[0] + 17}" cy="${head[1] - 5}" r="4.5" fill="${INK}"/>` + m + limb([sh, ...a1], 19, SKIN);
  });
})();
