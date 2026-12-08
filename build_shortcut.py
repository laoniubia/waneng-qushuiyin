#!/usr/bin/env python3
"""
构建并签名《万能去水印下载_v1.8》Apple 快捷指令 (.shortcut)
支持：抖音、小红书、快手、B站、微博、Instagram、X (Twitter)、TikTok、YouTube 等全球主流平台

使用方式：
  MEOWLOAD_API_KEY="你的MeowLoad接口Key" python3 build_shortcut.py
"""

import os
import plistlib
import subprocess
import uuid

VERSION = "v1.8"
API_URL = os.environ.get("MEOWLOAD_API_URL", "https://api.meowload.net/openapi/extract/post")
API_KEY = os.environ.get("MEOWLOAD_API_KEY", "YOUR_MEOWLOAD_API_KEY")
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

OBJ_REPLACEMENT = "\uFFFC"


def uid():
    return str(uuid.uuid4()).upper()


def var_attachment(var_name=None, action_uuid=None, output_name=None, var_type=None, coerce_class=None):
    """生成 WFTextTokenAttachment"""
    if var_type == "ExtensionInput":
        val = {"Type": "ExtensionInput"}
    elif action_uuid:
        val = {
            "Type": "ActionOutput",
            "OutputUUID": action_uuid,
        }
        if output_name:
            val["OutputName"] = output_name
    else:
        val = {
            "Type": "Variable",
            "VariableName": var_name,
        }
    if coerce_class:
        val["Aggrandizements"] = [
            {
                "Type": "WFCoercionVariableAggrandizement",
                "CoercionItemClass": coerce_class,
            }
        ]
    return {
        "Value": val,
        "WFSerializationType": "WFTextTokenAttachment",
    }


def token_string(*parts):
    """生成 WFTextTokenString"""
    text = []
    attachments = {}
    pos = 0
    for p in parts:
        if isinstance(p, str):
            text.append(p)
            pos += len(p)
        elif isinstance(p, dict):
            text.append(OBJ_REPLACEMENT)
            attachments[f"{{{pos}, 1}}"] = p
            pos += 1
        else:
            raise TypeError(f"Unsupported token part: {type(p)}")
    val = {"string": "".join(text)}
    if attachments:
        val["attachmentsByRange"] = attachments
    return {
        "Value": val,
        "WFSerializationType": "WFTextTokenString",
    }


def plain_token_string(s):
    return {
        "Value": {"string": s},
        "WFSerializationType": "WFTextTokenString",
    }


def dict_field_value(items):
    """构造 WFDictionaryFieldValue（用于 WFHTTPHeaders / WFJSONValues）"""
    arr = []
    for k, v in items:
        wf_val = v if isinstance(v, dict) else plain_token_string(str(v))
        arr.append({
            "WFItemType": 0,
            "WFKey": plain_token_string(k),
            "WFValue": wf_val,
        })
    return {
        "Value": {
            "WFDictionaryFieldValueItems": arr,
        },
        "WFSerializationType": "WFDictionaryFieldValue",
    }


def cond_input(attachment):
    return {
        "Type": "Variable",
        "Variable": attachment,
    }


def act(identifier, params=None):
    return {
        "WFWorkflowActionIdentifier": identifier,
        "WFWorkflowActionParameters": params or {},
    }


def build_shortcut_dict():
    actions = []

    # 0. 使用说明 & 小程序品牌注释
    actions.append(act("is.workflow.actions.comment", {
        "WFCommentActionText": (
            f"【万能去水印下载 {VERSION} · 微信小程序同名官方版】\n"
            "支持抖音、小红书、快手、B站、微博、Instagram、X(Twitter)、TikTok、YouTube 等全球主流平台。\n\n"
            "使用方式：\n"
            "1）复制作品分享口令/链接 → 直接运行本指令（自动读取剪贴板，一键存相册）\n"
            "2）或在 App 内点「分享 → 更多 → 本指令」一键无水印保存。\n\n"
            "⚙️ 首次使用请在第 1 步「获取 URL 内容」的请求头 x-api-key 中填入你的解析接口 Key。\n\n"
            "📱 微信搜一搜小程序「万能去水印下载」\n"
            "支持解析历史记录、高清封面提取、电脑/安卓端免安装随时用！"
        )
    }))

    # 1. 直接将 ShortcutInput（无共享输入时系统自动填入剪贴板）POST 给解析接口
    u_api = uid()
    actions.append(act("is.workflow.actions.downloadurl", {
        "UUID": u_api,
        "CustomOutputName": "parse",
        "WFURL": API_URL,
        "WFHTTPMethod": "POST",
        "WFHTTPBodyType": "JSON",
        "ShowHeaders": True,
        "WFHTTPHeaders": dict_field_value([
            ("Content-Type", "application/json"),
            ("Accept-Language", "zh"),
            ("x-api-key", API_KEY),
        ]),
        "WFJSONValues": dict_field_value([
            ("url", token_string({"Type": "ExtensionInput"})),
        ]),
    }))

    # 2. 解析返回 JSON 为词典
    u_dict = uid()
    actions.append(act("is.workflow.actions.detect.dictionary", {
        "UUID": u_dict,
        "CustomOutputName": "result",
        "WFInput": var_attachment(action_uuid=u_api, output_name="parse"),
    }))

    # 3. 提取 medias 列表
    u_medias = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_medias,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "medias",
        "WFInput": var_attachment(action_uuid=u_dict, output_name="result"),
    }))

    # 4. 如果 medias 有任意值 -> 过滤音频并清洗出纯净 URL 列表 -> 智能分流下载并存相册
    g_ok = uid()
    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_ok,
        "WFControlFlowMode": 0,
        "WFCondition": 100,  # Has Any Value
        "WFConditionalLegacyComparisonBehavior": True,
        "WFInput": cond_input(var_attachment(action_uuid=u_medias, output_name="词典值")),
    }))

    # 4.1 取第一项的 headers.Referer
    u_first_media = uid()
    actions.append(act("is.workflow.actions.getitemfromlist", {
        "UUID": u_first_media,
        "WFItemSpecifier": "First Item",
        "WFInput": var_attachment(action_uuid=u_medias, output_name="词典值"),
    }))

    u_headers = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_headers,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "headers",
        "WFInput": var_attachment(action_uuid=u_first_media, output_name="列表中的项目"),
    }))

    u_ref = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_ref,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "Referer",
        "WFInput": var_attachment(action_uuid=u_headers, output_name="词典值"),
    }))

    # 4.2 纯本地循环：跳过 media_type == "audio"，提取所有视频/图片 HTTPS 链接
    g_loop = uid()
    actions.append(act("is.workflow.actions.repeat.each", {
        "GroupingIdentifier": g_loop,
        "WFControlFlowMode": 0,
        "WFInput": var_attachment(action_uuid=u_medias, output_name="词典值"),
    }))

    u_mtype = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_mtype,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "media_type",
        "WFInput": var_attachment(var_name="Repeat Item"),
    }))

    g_not_audio = uid()
    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_not_audio,
        "WFControlFlowMode": 0,
        "WFCondition": 5,  # Is Not
        "WFConditionalActionString": "audio",
        "WFConditionalLegacyComparisonBehavior": True,
        "WFInput": cond_input(var_attachment(
            action_uuid=u_mtype,
            output_name="词典值",
            coerce_class="WFStringContentItem",
        )),
    }))

    u_res_url = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_res_url,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "resource_url",
        "WFInput": var_attachment(var_name="Repeat Item"),
    }))

    actions.append(act("is.workflow.actions.setvariable", {
        "WFVariableName": "mediaUrl",
        "WFInput": var_attachment(action_uuid=u_res_url, output_name="词典值"),
    }))

    g_variant = uid()
    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_variant,
        "WFControlFlowMode": 0,
        "WFCondition": 101,
        "WFConditionalLegacyComparisonBehavior": True,
        "WFInput": cond_input(var_attachment(var_name="mediaUrl")),
    }))

    u_variants = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_variants,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "variants",
        "WFInput": var_attachment(var_name="Repeat Item"),
    }))

    u_first_v = uid()
    actions.append(act("is.workflow.actions.getitemfromlist", {
        "UUID": u_first_v,
        "WFItemSpecifier": "First Item",
        "WFInput": var_attachment(action_uuid=u_variants, output_name="词典值"),
    }))

    u_v_url = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_v_url,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "video_url",
        "WFInput": var_attachment(action_uuid=u_first_v, output_name="列表中的项目"),
    }))

    actions.append(act("is.workflow.actions.setvariable", {
        "WFVariableName": "mediaUrl",
        "WFInput": var_attachment(action_uuid=u_v_url, output_name="词典值"),
    }))

    actions.append(act("is.workflow.actions.conditional", {
        "UUID": uid(),
        "GroupingIdentifier": g_variant,
        "WFControlFlowMode": 2,
    }))

    u_https = uid()
    actions.append(act("is.workflow.actions.text.replace", {
        "UUID": u_https,
        "WFReplaceTextFind": "http://",
        "WFReplaceTextReplace": "https://",
        "WFReplaceTextCaseSensitive": False,
        "WFReplaceTextRegularExpression": False,
        "WFInput": token_string({"Type": "Variable", "VariableName": "mediaUrl"}),
    }))

    actions.append(act("is.workflow.actions.conditional", {
        "UUID": uid(),
        "GroupingIdentifier": g_not_audio,
        "WFControlFlowMode": 2,
    }))

    u_loop_end = uid()
    actions.append(act("is.workflow.actions.repeat.each", {
        "UUID": u_loop_end,
        "GroupingIdentifier": g_loop,
        "WFControlFlowMode": 2,
    }))

    # 4.3 用原生 detect.link 清洗重复结果，彻底剔除空项/换行符，得到纯净的 URL 对象列表
    u_clean_urls = uid()
    actions.append(act("is.workflow.actions.detect.link", {
        "UUID": u_clean_urls,
        "WFInput": token_string({"Type": "ActionOutput", "OutputUUID": u_loop_end, "OutputName": "重复结果"}),
    }))

    u_count = uid()
    actions.append(act("is.workflow.actions.count", {
        "UUID": u_count,
        "WFCountType": "Items",
        "Input": var_attachment(action_uuid=u_clean_urls, output_name="URL"),
    }))

    # 4.4 智能分流下载：单文件循环外直下，多图集/实况逐个单 URL 下载后统一存相册
    g_single = uid()
    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_single,
        "WFControlFlowMode": 0,
        "WFCondition": 4,  # Is
        "WFNumberValue": 1,
        "WFConditionalLegacyComparisonBehavior": True,
        "WFInput": cond_input(var_attachment(action_uuid=u_count, output_name="数量")),
    }))

    u_one_url = uid()
    actions.append(act("is.workflow.actions.getitemfromlist", {
        "UUID": u_one_url,
        "WFItemSpecifier": "First Item",
        "WFInput": var_attachment(action_uuid=u_clean_urls, output_name="URL"),
    }))

    u_dl_one = uid()
    actions.append(act("is.workflow.actions.downloadurl", {
        "UUID": u_dl_one,
        "WFURL": token_string({"Type": "ActionOutput", "OutputUUID": u_one_url, "OutputName": "列表中的项目"}),
        "WFHTTPMethod": "GET",
        "Advanced": False,
        "ShowHeaders": True,
        "WFHTTPHeaders": dict_field_value([
            ("Referer", token_string({"Type": "ActionOutput", "OutputUUID": u_ref, "OutputName": "词典值"})),
            ("User-Agent", MOBILE_UA),
        ]),
    }))

    actions.append(act("is.workflow.actions.savetocameraroll", {
        "UUID": uid(),
        "WFInput": var_attachment(action_uuid=u_dl_one, output_name="URL的内容"),
    }))

    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_single,
        "WFControlFlowMode": 1,
    }))

    g_dl_loop = uid()
    actions.append(act("is.workflow.actions.repeat.each", {
        "GroupingIdentifier": g_dl_loop,
        "WFControlFlowMode": 0,
        "WFInput": var_attachment(action_uuid=u_clean_urls, output_name="URL"),
    }))

    u_dl_item = uid()
    actions.append(act("is.workflow.actions.downloadurl", {
        "UUID": u_dl_item,
        "WFURL": token_string({"Type": "Variable", "VariableName": "Repeat Item"}),
        "WFHTTPMethod": "GET",
        "Advanced": False,
        "ShowHeaders": True,
        "WFHTTPHeaders": dict_field_value([
            ("Referer", token_string({"Type": "ActionOutput", "OutputUUID": u_ref, "OutputName": "词典值"})),
            ("User-Agent", MOBILE_UA),
        ]),
    }))

    u_dl_loop_end = uid()
    actions.append(act("is.workflow.actions.repeat.each", {
        "UUID": u_dl_loop_end,
        "GroupingIdentifier": g_dl_loop,
        "WFControlFlowMode": 2,
    }))

    actions.append(act("is.workflow.actions.savetocameraroll", {
        "UUID": uid(),
        "WFInput": var_attachment(action_uuid=u_dl_loop_end, output_name="重复结果"),
    }))

    actions.append(act("is.workflow.actions.conditional", {
        "UUID": uid(),
        "GroupingIdentifier": g_single,
        "WFControlFlowMode": 2,
    }))

    # 4.5 完成后弹出清爽快捷菜单
    g_menu = uid()
    item_photos = "🖼️ 打开相册查看"
    item_wechat = "📱 去微信搜「万能去水印下载」小程序"
    item_done = "✅ 完成"

    actions.append(act("is.workflow.actions.choosefrommenu", {
        "GroupingIdentifier": g_menu,
        "WFControlFlowMode": 0,
        "WFMenuPrompt": token_string(
            "🎉 已保存 ",
            {"Type": "ActionOutput", "OutputUUID": u_count, "OutputName": "数量"},
            " 个无水印文件到相册\n微信搜「万能去水印下载」小程序，全平台随时用",
        ),
        "WFMenuItems": [item_photos, item_wechat, item_done],
    }))

    actions.append(act("is.workflow.actions.choosefrommenu", {
        "GroupingIdentifier": g_menu,
        "WFControlFlowMode": 1,
        "WFMenuItemTitle": item_photos,
    }))

    actions.append(act("is.workflow.actions.openapp", {
        "UUID": uid(),
        "WFAppIdentifier": "com.apple.mobileslideshow",
        "WFSelectedApp": {
            "BundleIdentifier": "com.apple.mobileslideshow",
            "Name": "照片",
            "TeamIdentifier": "0000000000",
        },
    }))

    actions.append(act("is.workflow.actions.choosefrommenu", {
        "GroupingIdentifier": g_menu,
        "WFControlFlowMode": 1,
        "WFMenuItemTitle": item_wechat,
    }))

    u_mp_name = uid()
    actions.append(act("is.workflow.actions.gettext", {
        "UUID": u_mp_name,
        "WFTextActionText": "万能去水印下载",
    }))

    actions.append(act("is.workflow.actions.setclipboard", {
        "WFInput": var_attachment(action_uuid=u_mp_name, output_name="文本"),
        "WFLocalOnly": False,
    }))

    actions.append(act("is.workflow.actions.openapp", {
        "UUID": uid(),
        "WFAppIdentifier": "com.tencent.xin",
        "WFSelectedApp": {
            "BundleIdentifier": "com.tencent.xin",
            "Name": "微信",
        },
    }))

    actions.append(act("is.workflow.actions.choosefrommenu", {
        "GroupingIdentifier": g_menu,
        "WFControlFlowMode": 1,
        "WFMenuItemTitle": item_done,
    }))

    actions.append(act("is.workflow.actions.choosefrommenu", {
        "UUID": uid(),
        "GroupingIdentifier": g_menu,
        "WFControlFlowMode": 2,
    }))

    # 5. Otherwise：解析失败
    actions.append(act("is.workflow.actions.conditional", {
        "GroupingIdentifier": g_ok,
        "WFControlFlowMode": 1,
    }))

    u_errmsg = uid()
    actions.append(act("is.workflow.actions.getvalueforkey", {
        "UUID": u_errmsg,
        "WFGetDictionaryValueType": "Value",
        "WFDictionaryKey": "message",
        "WFInput": var_attachment(action_uuid=u_dict, output_name="result"),
    }))

    actions.append(act("is.workflow.actions.alert", {
        "WFAlertActionTitle": "万能去水印下载 · 解析失败",
        "WFAlertActionMessage": token_string(
            "未提取到无水印文件，请先复制作品分享链接再试。\n接口提示：",
            {"Type": "ActionOutput", "OutputUUID": u_errmsg, "OutputName": "词典值"},
            "\n\n💡 也可以在微信搜索「万能去水印下载」小程序体验完整版。",
        ),
        "WFAlertActionCancelButtonShown": False,
    }))

    actions.append(act("is.workflow.actions.conditional", {
        "UUID": uid(),
        "GroupingIdentifier": g_ok,
        "WFControlFlowMode": 2,
    }))

    return {
        "WFWorkflowMinimumClientVersion": 1113,
        "WFWorkflowMinimumClientVersionString": "1113",
        "WFWorkflowClientVersion": "4711",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 4292093695,  # Apple Shortcuts Official Green
            "WFWorkflowIconGlyphNumber": 59771,
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": [
            "WFURLContentItem",
            "WFStringContentItem",
            "WFRichTextContentItem",
            "WFSafariWebPageContentItem",
        ],
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowHasOutputFallback": False,
        "WFQuickActionSurfaces": [],
        "WFWorkflowTypes": [
            "ActionExtension",
            "NCWidget",
            "WFWorkflowTypeShowInSearch",
        ],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFWorkflowNoInputBehavior": {
            "Name": "WFWorkflowNoInputBehaviorGetClipboard",
            "Parameters": {},
        },
        "WFWorkflowActions": actions,
    }


def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    unsigned_path = os.path.join(out_dir, f"unsigned_万能去水印下载_{VERSION}.shortcut")
    signed_path = os.path.join(out_dir, f"万能去水印下载_{VERSION}.shortcut")

    data = build_shortcut_dict()
    with open(unsigned_path, "wb") as f:
        plistlib.dump(data, f, fmt=plistlib.FMT_BINARY)

    print(f"Wrote unsigned shortcut: {unsigned_path} ({os.path.getsize(unsigned_path)} bytes)")

    cmd = [
        "/usr/bin/shortcuts",
        "sign",
        "--mode", "anyone",
        "--input", unsigned_path,
        "--output", signed_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print("sign failed:", res.stderr)
        raise SystemExit(res.returncode)

    os.remove(unsigned_path)
    print(f"Signed shortcut ready: {signed_path} ({os.path.getsize(signed_path)} bytes)")


if __name__ == "__main__":
    main()
