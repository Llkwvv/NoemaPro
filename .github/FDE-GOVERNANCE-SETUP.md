# NoemaPro 独立准入接入（候选，未部署）

本次是 DEC-NOEMA-GATE-001 的控制面接入，不解除业务理解锁。专用 App 检查名 `fde-governance/admission`；旧 `noema-phase-gate` 仍为诊断。无需常驻服务器，但必须由仓库所有者管理独立 App 与 environment。

## 一次性受信配置

1. 所有者创建仅自身账户可安装的 GitHub App，名可用 Noema FDE Governance（全球唯一名称如冲突自行调整）。关闭 Webhook；Repository permissions: Checks Read & write、Contents Read-only、Pull requests Read-only（供发布前读取 PR）；Metadata 默认 read。不要赋予 Administration、Actions、Contents write、Secrets 写等权限。安装仅 NoemaPro。生成私钥，绝不提交仓库或发送至聊天。
2. 仓库 Settings > Environments 创建 `fde-governance`，Deployment branches and tags 选 Selected branches and tags，只添加 Branch `main`，不要添加 tag、PR merge ref 或通配符，不设置每次人工审核。Environment secret `FDE_APP_PRIVATE_KEY` 为 App PEM 原文，environment variable `FDE_APP_ID` 为数字 App ID，`FDE_GATE_POLICY` 为下列 JSON。不要使用普通 repository secret 保存该 App key。确保普通研发身份无法编辑 environment、App 或规则集。
3. 独立审查 PR #13：当前旧检查对控制面返回 REVIEW_REQUIRED 属预期；确认只有固定中央 Skill 和本接入控制面，未放行下游。所有者通过正常 PR squash/rebase 合并该一次性控制面变更（无需关闭现有规则集，不设绕过）。不要把控制面 PR 当普通业务通过。检查 main 文件及 tree；在启用必需检查前不合并其他 PR。
4. 在新 main 基线上重建隔离正反例（原 #11 / #12 为历史用例，不直接使用旧基线），触发新 PR 的 opened/synchronize 事件。核验专用 App 实际在各自精确 head SHA 发布 failure/success，核对 base、App id、check 名；候选不得 checkout。只有通过此验证才在 Active FDE Governance 规则集增加 Require status checks to pass，选择 `fde-governance/admission` 且指定专用 App 为 expected source，勾选 Require branches to be up to date before merging。不接受任意来源或普通 Actions 名称。检查分支保护、空绕过列表、线性历史继续生效，禁止非受信身份修改规则集和 environment。
5. 使用普通研发身份和隔离反例验证未通过无法合并且 main SHA 不变；正例核验通过，测试文件不得作为业务成果合并。检查 app 来源、检查重放、最新 base 变化与伪造同名检查。外部策略变更不得沿用旧成功检查：需要由可信控制面协调使旧候选失效（重新基线/新 SHA 并复查所有未合并候选），并核验没有旧通过可被重放；当前策略保持固定，动态更新机制未实现。失败或缺证据均标记 NOT_ENFORCED。现有用户要求只在实际生效后恢复下游推进；本阶段业务理解在授权内继续。

当前外部策略模板（仅用于实际授权边界，所有者独立核对后复制到 environment variable；不是候选自动授权）：

```json
{
  "schema": 1,
  "project_id": "Llkwvv/NoemaPro",
  "protected_ref": "refs/heads/main",
  "protected_paths": [
    "Raw",
    "docs"
  ],
  "routes": [
    {
      "id": "current-business",
      "roots": [
        "Noema/docs/01_business-understanding"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 current business understanding; no phase closure",
      "objectives": []
    },
    {
      "id": "isolated-exploration",
      "roots": [
        "Noema/docs/exploration"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 only separately authorized isolated exploration",
      "objectives": []
    },
    {
      "id": "independent-data-prep",
      "roots": [
        "data-prep"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 independent data preparation only within actual authorization",
      "objectives": []
    },
    {
      "id": "locked-downstream",
      "roots": [
        "Noema/docs/01_normalize-project-requirements",
        "Noema/docs/02_requirement-playground",
        "Noema/docs/03_prototype-design",
        "Noema/docs/04_frontend-prototype",
        "Noema/docs/PRD.md",
        "Noema/docs/specs",
        "Noema/docs/architecture",
        "Noema/frontend",
        "Noema/backend",
        "Noema/evals"
      ],
      "kind": "deny",
      "basis": "DEC-NOEMA-GATE-001 business understanding incomplete",
      "objectives": []
    }
  ]
}
```

当前 deny 路由锁住全部依赖下游；不通过修改候选文件自动解除。阶段闭环后独立受信主体依据实际证据维护外部策略，按中央 1.13.0 repository-enforcement.md 配置 stage-required 及受信证明（本适配器当前未接入签名计划/证明的传输，不能宣称动态 stage-required 已部署；无证明时默认拒绝）。项目普通 AGENTS、Skill、工作流修改仍为独立受审控制面；未来需由所有者建立受控更新通道，不可由候选自解锁。不要把普通 PR 审批作为每次开发的必要操作。

## 限制

仓库公开，不能公开 PEM/私有资料/凭证。使用受保护 main 的 pull_request_target，仅读取候选 Git 对象；独立 App 检查绑定实际 PR head。GitHub 环境的 main 限制与预期 App 来源必须真实配置；普通 Actions 成功不能替代。当前连接器无法设置 App、environment、规则集，亦无法代表独立所有者审核。未真实运行 App 集成；中央 Git 回归与原项目诊断成功不等于生产强制生效。保留现有阶段锁。
