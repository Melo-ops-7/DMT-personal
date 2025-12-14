import json

import httpx

from shared.infrastructure.external.mbz_client import (
    HttpMbzClient,
    extract_request_token,
    parse_member_info_payload,
)


def test_extract_request_token_priority():
    assert extract_request_token("t1", "t2", "Bearer t3") == "t1"
    assert extract_request_token(None, "t2", "Bearer t3") == "t2"
    assert extract_request_token(None, None, "Bearer t3") == "t3"
    assert extract_request_token(None, None, None) is None


def test_parse_member_info_payload():
    payload = {
        "success": True,
        "code": 20000,
        "data": {
            "userInfo": {
                "id": "2056989338129068034",
                "nickname": "孙老师-666",
                "isVip": 2,
                "dayStudyTime": 120,
                "weekStudyTime": 600,
                "monthStudyTime": 2400,
                "quarterStudyTime": 5000,
                "preDayRank": 3,
            }
        },
    }
    info = parse_member_info_payload(payload)
    assert info is not None
    assert info.id == "2056989338129068034"
    assert info.nickname == "孙老师-666"
    assert info.is_vip == 2
    assert info.day_study_time == 120
    assert info.pre_day_rank == 3


def test_http_mbz_client_endpoints():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.content.decode("utf-8") if request.content else ""
        calls.append((request.method, str(request.url), dict(request.headers), body))

        if "getAllSubject" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "list": [
                            {
                                "id": "1934275035996008450",
                                "title": "人工智能",
                                "children": [{"id": "2114657205011783682", "title": "大模型算法开发岗"}],
                            }
                        ]
                    },
                },
            )
        if "getFrontCourseList" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "total": 1,
                        "current": 1,
                        "pages": 1,
                        "items": [
                            {
                                "id": "c_front_1",
                                "title": "Transformer热身赛",
                                "description": "<p>入门</p>",
                                "duration": 5293.0,
                                "price": 0.0,
                                "lessonNum": 8,
                                "subjectId": "2114657205011783682",
                                "subjectParentId": "1934275035996008450",
                            }
                        ],
                    },
                },
            )
        if "getUsersCourseList" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "items": [{"id": "c_owned_1", "title": "我购买的课程", "lessonNum": 10}]
                    },
                },
            )
        if "getMemberInfo" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {"userInfo": {"id": "u_1", "nickname": "学员", "isVip": 1}},
                },
            )
        if "loginCredentials" in str(request.url):
            return httpx.Response(200, json={"success": True, "code": 20000, "data": {}})
        return httpx.Response(404)

    client = HttpMbzClient(base_url="https://www.mbz-edu.cn")
    client._client = httpx.Client(transport=httpx.MockTransport(handler))

    # 1. 分类树（带缓存）
    tree = client.get_subject_tree()
    assert tree[0].title == "人工智能"
    client.get_subject_tree()
    assert sum(1 for c in calls if "getAllSubject" in c[1]) == 1

    # 2. 前台全量课程 {} 与 一级课程 {subjectId:"", subjectParentId}
    all_res = client.get_front_courses()
    assert all_res["total"] == 1
    assert all_res["items"][0].description == "入门"
    assert json.loads(calls[-1][3]) == {}

    l1_res = client.get_front_courses(subject_id="", subject_parent_id="1934275035996008450")
    assert len(l1_res["items"]) == 1
    assert json.loads(calls[-1][3]) == {
        "subjectId": "",
        "subjectParentId": "1934275035996008450",
    }

    # 3. 已购课程（无 token 返回空，有 token 带入 header）
    assert client.get_purchased_courses(token=None) == []
    owned = client.get_purchased_courses(token="tok_abc")
    assert owned[0].id == "c_owned_1"
    assert calls[-1][2]["token"] == "tok_abc"

    # 4. 会员信息与登录凭证检查
    member = client.get_member_info(token="tok_abc")
    assert member is not None and member.id == "u_1"
    assert client.check_credentials(token="tok_abc") is True
