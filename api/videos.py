import logging
import re
import uuid

from fastapi.responses import StreamingResponse

from config import settings
from problem import ServiceError
import services
from realtime import hub

log = logging.getLogger("catalog")


def sniff(data):
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    raise ServiceError("UNSUPPORTED_VIDEO_TYPE", "Разрешены только MP4 и WebM с корректной сигнатурой")


async def upload(request, db, user, lesson_id):
    lesson = services.lesson_get(db, lesson_id, user)
    settings.video_dir.mkdir(parents=True, exist_ok=True)
    temp = settings.video_dir / (str(uuid.uuid4()) + ".part")
    final = None
    total = 0
    first = bytearray()
    old = lesson.video_key
    committed = False
    try:
        with temp.open("wb") as output:
            async for chunk in request.stream():
                total += len(chunk)
                if total > settings.max_video_mb * 1024 * 1024:
                    raise ServiceError("VIDEO_TOO_LARGE", f"Максимальный размер — {settings.max_video_mb} МБ")
                if len(first) < 12:
                    first.extend(chunk[: 12 - len(first)])
                if len(first) >= 12:
                    sniff(first)
                output.write(chunk)
        kind = sniff(first)
        key = f"{uuid.uuid4()}.{kind}"
        final = services.video_path(key)
        temp.replace(final)
        lesson.video_key, lesson.video_type, lesson.video_size = key, kind, total
        services.commit(db)
        committed = True
        services.remove_file(old)
        hub.publish({"type": "course.updated", "courseId": lesson.course_id})
        return services.lesson_out(lesson, admin=True)
    except BaseException:
        temp.unlink(missing_ok=True)
        if final is not None and not committed:
            # After a failed DB transaction the new file cannot have an owner.
            final.unlink(missing_ok=True)
        raise


def download(db, user, lesson_id, range_header):
    lesson = services.lesson_get(db, lesson_id, user)
    if not lesson.video_key:
        raise ServiceError("VIDEO_NOT_FOUND")
    path = services.video_path(lesson.video_key)
    if not path.is_file():
        log.warning("video_missing lesson=%s", lesson_id)
        raise ServiceError("VIDEO_NOT_FOUND")
    size = path.stat().st_size
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    start, end, status = 0, size - 1, 200
    if range_header:
        match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", range_header, flags=re.ASCII | re.IGNORECASE)
        try:
            if match is None or not any(match.groups()):
                raise ValueError
            a, b = match.groups()
            if a:
                start, end = int(a), min(int(b), size - 1) if b else size - 1
            else:
                if int(b) <= 0:
                    raise ValueError
                start = max(0, size - int(b))
            if start >= size or start > end:
                raise ValueError
        except ValueError:
            raise ServiceError("RANGE_NOT_SATISFIABLE", headers={"Content-Range": f"bytes */{size}"}) from None
        status = 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    length = end - start + 1
    headers["Content-Length"] = str(length)

    def chunks():
        with path.open("rb") as video:
            video.seek(start)
            remaining = length
            while remaining:
                chunk = video.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    return StreamingResponse(chunks(), status_code=status, media_type="video/" + lesson.video_type, headers=headers)
