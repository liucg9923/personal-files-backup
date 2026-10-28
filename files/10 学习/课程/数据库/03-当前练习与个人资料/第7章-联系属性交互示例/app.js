// 每条联系记录 = [左边的实体, 右边的实体, 联系属性的值]
const scenarios = {
  advisor: {
    title: "advisor：教师指导学生。初始规则：每个学生只有一位导师（多对一）",
    left: "教师", right: "学生", rel: "advisor", attr: "date",
    records: [
      ["Katz", "Shankar", "2007-06"],
      ["Katz", "Zhang", "2006-06"],
      ["Srinivasan", "Brown", "2009-06"],
    ],
  },
  takes: {
    title: "takes：学生选修开课。规则：学生选多门课，一门课有多个学生（多对多）",
    left: "学生", right: "开课", rel: "takes", attr: "grade",
    records: [
      ["Shankar", "数据库", "A"],
      ["Shankar", "操作系统", "B"],
      ["Zhang", "数据库", "A-"],
    ],
  },
};

const places = { rel: "放在联系上", left: "放在左边实体上", right: "放在右边实体上" };

// 当前状态
let current = "advisor";
let place = "rel";
let records = [];

function $(id) { return document.getElementById(id); }

// 把记录按某一边的实体分组：实体名 -> 它对应的所有属性值
function groupBy(side) {
  const idx = side === "left" ? 0 : 1;
  const groups = new Map();
  for (const r of records) {
    if (!groups.has(r[idx])) groups.set(r[idx], []);
    groups.get(r[idx]).push(r[2]);
  }
  return groups;
}

// 某一边的实体最多出现在几条联系里
function maxCount(side) {
  let max = 0;
  for (const values of groupBy(side).values()) max = Math.max(max, values.length);
  return max;
}

function renderButtons() {
  $("scenario-buttons").innerHTML = "";
  for (const key in scenarios) {
    const b = document.createElement("button");
    b.textContent = scenarios[key].rel;
    b.className = key === current ? "active" : "";
    b.onclick = () => { current = key; place = "rel"; resetData(); };
    $("scenario-buttons").appendChild(b);
  }

  const s = scenarios[current];
  $("place-buttons").innerHTML = "";
  for (const key in places) {
    const b = document.createElement("button");
    const target = key === "rel" ? s.rel : key === "left" ? s.left : s.right;
    b.textContent = `${places[key]}（${target}）`;
    b.className = key === place ? "active" : "";
    b.onclick = () => { place = key; render(); };
    $("place-buttons").appendChild(b);
  }
}

function renderTable() {
  const s = scenarios[current];
  let html = "<table>";
  let conflicts = [];

  if (place === "rel") {
    html += `<tr><th>${s.left}</th><th>${s.right}</th><th>${s.attr}</th></tr>`;
    for (const r of records) html += `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`;
  } else {
    const name = place === "left" ? s.left : s.right;
    html += `<tr><th>${name}</th><th>${s.attr}</th></tr>`;
    for (const [entity, values] of groupBy(place)) {
      if (values.length > 1) {
        conflicts.push(entity);
        html += `<tr><td>${entity}</td><td class="conflict">${values.join("？")}？</td></tr>`;
      } else {
        html += `<tr><td>${entity}</td><td>${values[0]}</td></tr>`;
      }
    }
  }
  $("table").innerHTML = html + "</table>";
  return conflicts;
}

function renderVerdict(conflicts) {
  const s = scenarios[current];
  const v = $("verdict");
  if (place === "rel") {
    v.className = "verdict ok";
    v.textContent = `✅ 合法：每条联系记录由"${s.left} + ${s.right}"确定，各自存一个 ${s.attr}。`;
  } else if (conflicts.length === 0) {
    const name = place === "left" ? s.left : s.right;
    v.className = "verdict ok";
    v.textContent = `✅ 合法：每个${name}只出现在一条联系里，只对应一个 ${s.attr}。`;
  } else {
    v.className = "verdict bad";
    v.textContent = `❌ 不合法：${conflicts.join("、")} 出现在多条联系里，一个格子要存多个 ${s.attr}。`;
  }

  const l = maxCount("left"), r = maxCount("right");
  // 只出现一次的那一边是"多"的一方
  const type = l === 1 && r === 1 ? "一对一"
             : r === 1 ? `一对多，${s.right}是“多”的一方`
             : l === 1 ? `多对一，${s.left}是“多”的一方`
             : "多对多";
  $("stats").textContent =
    `按当前数据：每个${s.left}最多出现 ${l} 次，每个${s.right}最多出现 ${r} 次 → 看起来是${type}`;
}

function renderER() {
  const s = scenarios[current];
  $("er-left").textContent = s.left;
  $("er-right").textContent = s.right;
  $("er-rel").textContent = s.rel;
  for (const key of ["left", "rel", "right"]) {
    const el = $("attr-" + key);
    el.textContent = s.attr;
    el.className = key === place ? "attr show" : "attr";
  }
  $("in-left").placeholder = s.left;
  $("in-right").placeholder = s.right;
  $("in-value").placeholder = s.attr;
}

function render() {
  renderButtons();
  renderER();
  renderVerdict(renderTable());
  $("scenario-title").textContent = scenarios[current].title;
}

function resetData() {
  records = scenarios[current].records.map(r => [...r]);
  render();
}

$("btn-add").onclick = () => {
  const r = [$("in-left").value.trim(), $("in-right").value.trim(), $("in-value").value.trim()];
  if (r.some(x => x === "")) { alert("三个框都要填写"); return; }
  // 联系实例由参与的实体唯一标识，同一对实体不能有两条联系记录
  if (records.some(x => x[0] === r[0] && x[1] === r[1])) {
    alert(`"${r[0]} + ${r[1]}"已经有一条联系了。联系实例由参与的实体唯一标识，不能重复。`);
    return;
  }
  records.push(r);
  for (const id of ["in-left", "in-right", "in-value"]) $(id).value = "";
  render();
};
$("btn-reset").onclick = resetData;

resetData();
