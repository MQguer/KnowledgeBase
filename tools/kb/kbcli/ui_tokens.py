"""Offline pages share one badge palette so cards look identical everywhere."""

BADGE_CSS = r'''

/* 类型 / 状态 / 需求进度：评审页与离线工作台共用 */
.badge.type{border-color:currentColor}
.ty-module{color:#1d4ed8;border-color:#bfdbfe;background:#eff6ff}
.ty-rule{color:#0f766e;border-color:#99f6e4;background:#f0fdfa}
.ty-concept{color:#6d28d9;border-color:#ddd6fe;background:#f5f3ff}
.ty-requirement{color:#b45309;border-color:#fde68a;background:#fffbeb}
.ty-pitfall{color:#b91c1c;border-color:#fecaca;background:#fef2f2}
.ty-decision{color:#4338ca;border-color:#c7d2fe;background:#eef2ff}
.ty-interface,.ty-flow{color:#0369a1;border-color:#bae6fd;background:#f0f9ff}
.st-draft{color:#475569;border-color:#e2e8f0;background:#f8fafc}
.st-active{color:#047857;border-color:#a7f3d0;background:#ecfdf5}
.st-stale{color:#c2410c;border-color:#fed7aa;background:#fff7ed}
.st-deprecated,.st-archived{color:#52525b;border-color:#e4e4e7;background:#f4f4f5}
.w-work{color:#3730a3;border-color:#c7d2fe;background:#eef2ff}
@media(prefers-color-scheme:dark){
.ty-module{background:#172554;color:#93c5fd;border-color:#1e3a8a}.ty-rule{background:#042f2e;color:#5eead4;border-color:#115e59}.ty-concept{background:#2e1065;color:#c4b5fd;border-color:#4c1d95}.ty-requirement{background:#451a03;color:#fcd34d;border-color:#78350f}.ty-pitfall{background:#450a0a;color:#fca5a5;border-color:#7f1d1d}.ty-decision{background:#1e1b4b;color:#a5b4fc;border-color:#3730a3}.ty-interface,.ty-flow{background:#082f49;color:#7dd3fc;border-color:#0c4a6e}
.st-draft{background:#1e293b;color:#cbd5e1;border-color:#334155}.st-active{background:#052e22;color:#6ee7b7;border-color:#047857}.st-stale{background:#431407;color:#fdba74;border-color:#9a3412}.st-deprecated,.st-archived{background:#27272a;color:#a1a1aa;border-color:#3f3f46}.w-work{background:#1e1b4b;color:#a5b4fc;border-color:#3730a3}
}
'''
