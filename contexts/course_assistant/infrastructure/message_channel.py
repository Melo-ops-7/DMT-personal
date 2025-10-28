"""督学消息触达通道桩实现（`MessageChannelPort`）。"""

import uuid


class StubMessageChannel:
    """记录已发送督学消息的内存存根实现，后续可替换为短信/企微网关。"""

    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send(self, student_id: str, content: str) -> str:
        msg_id = "msg_" + uuid.uuid4().hex[:12]
        self.sent.append(
            {
                "messageId": msg_id,
                "studentId": student_id,
                "content": content,
            }
        )
        return msg_id
