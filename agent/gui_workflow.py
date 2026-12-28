"""LangGraph GUI 工作流：Planner 规划步骤，Observer 感知页面，Router 判断执行条件，
Executor 执行操作，Validator 验证结果并推进下一步，直到全部完成或失败。

第一版用 FakeUI 模拟 Mech-Vision 的欢迎页和案例库，不启动软件。在仓库根目录运行：

    python agent/gui_workflow.py              # 正常场景
    python agent/gui_workflow.py fail         # 其他场景见 SCENARIOS
"""

from __future__ import annotations

import sys
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict, total=False):
    """所有节点共享的运行记录。total=False：工作流刚开始时很多字段还没有产生。"""

    case: str
    keyword: str
    expected: str

    steps: list[str]
    index: int

    page: str
    status: str
    error: str


class FakeUI:
    """模拟 Mech-Vision 的欢迎页和案例库，后续替换为 pages/ 下已有的 Page Object。"""

    CATALOG = ["纸箱码垛", "零件分拣", "托盘码垛"]

    def __init__(self) -> None:
        self.page = "welcome"
        self.query = ""
        self.results: list[str] = []

    def open_library(self) -> None:
        """从欢迎页进入案例库。"""
        self.page = "library"

    def search(self, keyword: str) -> None:
        """在案例库中按关键字过滤案例。"""
        self.query = keyword
        self.results = [name for name in self.CATALOG if keyword in name]

    def close_library(self) -> None:
        """从案例库返回欢迎页。"""
        self.page = "welcome"


# 每个动作允许执行的页面，防止在错误的页面执行操作
REQUIRED_PAGE = {
    "open_library": "welcome",
    "search": "library",
    "assert_contains": "library",
    "close_library": "library",
}

# 只检查结果、不操作界面的断言类步骤，由 router 直接送往 validator
ASSERT_STEPS = {"assert_contains"}

# 场景及其工作流输入，case 决定 planner 生成的计划
SCENARIOS: dict[str, State] = {
    "pass": {"case": "pass", "keyword": "码垛", "expected": "码垛"},
    "fail": {"case": "fail", "keyword": "码垛", "expected": "机械臂"},
    "wrong_page": {"case": "wrong_page", "keyword": "码垛", "expected": "码垛"},
    "unsupported": {"case": "unsupported", "keyword": "码垛", "expected": "码垛"},
}

# 每步计划约消耗 4 个超步（observer、router、executor、validator），LangGraph 默认上限 25 只够 6 步
RECURSION_LIMIT = 100


def current(s: State) -> str:
    """返回当前要执行的步骤。"""
    return s["steps"][s["index"]]


def planner(s: State) -> State:
    """生成执行计划。接入大模型后只替换这里的规划逻辑。"""
    if s["case"] == "wrong_page":
        steps = ["search"]  # 未打开案例库就搜索，由 router 拦截
    elif s["case"] == "unsupported":
        steps = ["open_library", "rename_solution"]  # rename_solution 未注册
    else:
        steps = ["open_library", "search", "assert_contains", "close_library"]
    return {"steps": steps, "index": 0, "status": "RUNNING", "error": ""}


def router(s: State) -> State:
    """判断当前步骤能否执行：未注册或页面不符时结束工作流。"""
    action = current(s)
    if action not in REQUIRED_PAGE:
        return {"status": "UNSUPPORTED", "error": f"未注册动作 {action}"}
    required = REQUIRED_PAGE[action]
    if s["page"] != required:
        return {"status": "ERROR", "error": f"{action} 要求页面 {required}，当前 {s['page']}"}
    return {"status": "RUNNING"}


def after_router(s: State) -> str:
    """操作类步骤进入 executor，断言类步骤直接进入 validator，其余结束。"""
    if s["status"] != "RUNNING":
        return END
    return "validator" if current(s) in ASSERT_STEPS else "executor"


def after_validator(s: State) -> str:
    """当前步骤通过且还有步骤时回到 observer，否则结束。"""
    return "observer" if s["status"] == "RUNNING" else END


def build_graph(ui: FakeUI):
    """连接各节点并编译。依赖 ui 的节点定义在这里，直接闭包访问 ui。"""

    def observer(s: State) -> State:
        """感知当前页面。"""
        return {"page": ui.page}

    def executor(s: State) -> State:
        """执行当前的操作步骤。"""
        action = current(s)
        if action == "open_library":
            ui.open_library()
        elif action == "search":
            ui.search(s["keyword"])
        elif action == "close_library":
            ui.close_library()
        return {"page": ui.page}

    def validator(s: State) -> State:
        """验证当前步骤的结果，通过后推进到下一步。"""
        action = current(s)
        # 检查搜索结果列表而不是搜索框，避免搜索框本身含有关键字而误判通过
        if action == "assert_contains" and not any(s["expected"] in name for name in ui.results):
            return {"status": "FAIL", "error": "搜索结果不符合预期"}
        index = s["index"] + 1
        return {"index": index, "status": "PASS" if index == len(s["steps"]) else "RUNNING"}

    graph = StateGraph(State)
    graph.add_node("planner", planner)
    graph.add_node("observer", observer)
    graph.add_node("router", router)
    graph.add_node("executor", executor)
    graph.add_node("validator", validator)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "observer")
    graph.add_edge("observer", "router")
    graph.add_conditional_edges("router", after_router, ["executor", "validator", END])
    graph.add_edge("executor", "validator")
    graph.add_conditional_edges("validator", after_validator, ["observer", END])
    return graph.compile()


def run(initial: State) -> State:
    """执行工作流，边运行边打印计划和每一步，返回最终的 State。"""
    ui = FakeUI()
    state: State = dict(initial)

    app = build_graph(ui)
    stream = app.stream(initial, stream_mode="updates", config={"recursion_limit": RECURSION_LIMIT})
    for chunk in stream:
        for node, update in chunk.items():
            state.update(update)
            if node == "planner":
                print("计划 " + " -> ".join(state["steps"]))
                print()
            elif node == "router":
                print(f"步骤 {state['index'] + 1} | 页面 {state['page']} | {current(state)}")
            elif node == "executor" and current(state) == "search":
                print(f"  搜索结果 {ui.results}")
            if node in ("router", "validator") and state["error"]:
                print(f"  原因 {state['error']}")

    print(f"\n结果 {state['status']}")
    return state


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "pass"
    if name not in SCENARIOS:
        sys.exit(f"未知场景 {name}，可选：{', '.join(SCENARIOS)}")
    sys.exit(run(SCENARIOS[name])["status"] != "PASS")
