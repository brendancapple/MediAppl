import os.path

import cv2
import numpy as np
from ebooklib import epub
from tinytag import TinyTag
from exif import Image as Exif
from enum import Enum

LANGUAGE_CODES = {
    'und': 'unknown',
    'en': 'English',
    'en-US': 'English',
    'en-UK': 'English',
    'es': 'Español',
    'jp': '日本語',
    'de': 'Deutsch',
    'he': 'עברית',
    'hi': 'हिंदी',
    'ko': '한국어',
    'fr': 'Français',
    'zh': '中文',
    'ru': 'русский',
}


# Trie
def list_tree(d: dict) -> list:
    output = []
    if "" in d:
        output.append(d[""])
    for e in d.keys():
        if e == "":
            continue
        for a in list_tree(e):
            output.append(a)
    return output


class Trie:
    def __init__(self):
        self.root = dict()

    def add(self, key: str, separator: str, value):
        key_list = key.split(separator)
        current_dict = self.root
        for k in key_list:
            if k not in current_dict:
                current_dict[k] = dict()
            current_dict = current_dict[k]
        current_dict[""] = value

    def get(self, key: str, separator: str):
        key_list = key.split(separator)
        current_dict = self.root
        for k in key_list:
            if k not in current_dict:
                return None
            current_dict = current_dict[k]
        if "" in current_dict:
            return current_dict[""]
        else:
            return None

    def remove(self, key: str, separator: str):
        key_list = key.split(separator)
        current_dict = self.root
        for k in key_list:
            if k not in current_dict:
                return
            current_dict = current_dict[k]
        if "" in current_dict:
            current_dict.remove("")

    def list_after(self, key: str, separator: str):
        key_list = key.split(separator)
        current_dict = self.root
        for k in key_list:
            if k not in current_dict:
                return None
            current_dict = current_dict[k]
        return list_tree(current_dict)

    def list(self) -> list:
        return list_tree(self.root)


# Dictionary Add
def dictionary_list_add(d: dict, k, e):
    if k not in d:
        d[k] = []
    d[k].append(e)


def dictionary_list_remove(d: dict, k, e):
    if k not in d:
        return
    if e not in d[k]:
        return
    d[k].remove(e)
    if len(d[k]) <= 0:
        d.pop(k)


def dictionary_force_increment(d: dict, k):
    if k not in d:
        d[k] = 1
    else:
        d[k] += 1


# Set Operations
def powerset(s):
    n = len(s)
    result = set()

    # Iterate through all subsets (represented by 0 to 2^n - 1)
    for i in range(1 << n):
        subset = ""
        for j in range(n):
            # Check if the j-th bit is set in i
            if i & (1 << j):
                subset += " " + s[j]

        result.add(subset.strip())

    return list(result)


# Sorting
class SortingElements(Enum):
    PATH = 1
    NAME = 2
    AUTHOR = 4
    SERIES = 8
    VOL = 16
    LANGUAGE = 32
    RATING = 64
    RELEASE = 128
    RESOLUTION = 256
    TAGS = 512


def chapter_cleanup(chapter_paths: list) -> list:
    output: list = []
    for chapter in chapter_paths:
        if "._" in chapter:
            continue
        output.append(chapter)
    return output


def chapter_sort(chapter_paths: list) -> list:
    chapter_paths = chapter_cleanup(chapter_paths)
    output: list = [""] * (len(chapter_paths) + 1)

    for chapter in chapter_paths:
        chapter = chapter.replace("\\", "/")
        named_index: str = chapter[chapter.rfind("/")+1 : chapter.rfind(".")]

        if not named_index.isdigit():
            output.append(chapter)
            continue

        output[int(named_index)] = chapter

    for i in range(len(output)-1, -1, -1):
        if output[i] == "":
            output.pop(i)
    return output


# Hashing
def hash_string(string: str) -> int:
    total = 0
    for c in string:
        total += ord(c)
    return total


# Metadata Evaluation
def judge_better_result(path: str, s1: str, s2: str) -> int:
    path = path.lower()
    s1 = s1.lower().strip()
    s2 = s2.lower().strip()
    p1, p2 = 0, 0

    if s1 == "unknown" and s2.lower() == "unknown":
        return 0
    if s1 == "unknown":
        return -1
    if s2 == "unknown":
        return 1

    if " " in s1:
        p1 += 1
    if " " in s2:
        p2 += 1

    if s1 in path:
        p1 -= 1
    if s2 in path:
        p2 -= 1

    if len(s1) > len(s2):
        p1 += 1
    if len(s1) < len(s2):
        p2 += 1

    return p1 - p2  # Positive if p1 is greater, Negative if p2 is greater, Zero if equal


# Metadata Grabbing
def get_epub_metadata(epub_path: str):
    print("get_epub_metadata of " + epub_path)
    try:
        book = epub.read_epub(epub_path)
    except:
        return "unknown", "unknown", "unknown"
    name = book.get_metadata('DC', 'title')[0][0]
    print(name)
    author = book.get_metadata('DC', 'creator')[0][0]
    print(author)
    language = book.get_metadata('DC', 'language')[0][0]
    if language in LANGUAGE_CODES:
        language = LANGUAGE_CODES[language]
    print(language)
    del book
    return name, author, language


def cache_epub_cover(db_dir: str, cache: str, epub_path: str) -> str:
    epub_name = epub_path[epub_path.rfind("/")+1:epub_path.rfind(".")]
    image_path = db_dir + cache + "/" + epub_name + ".jpg"
    if os.path.exists(image_path):
        print(epub_path + " exists")
        return image_path

    print("cache_epub_cover of " + epub_path)
    book = epub.read_epub(epub_path)
    print("book read")
    try:
        cover_data = book.get_item_with_id('cover-image').get_content()
    except:
        return "unknown"
    del book
    nparr = np.frombuffer(cover_data, np.uint8)
    del cover_data

    if not os.path.exists(db_dir + cache):
        os.mkdir(db_dir + cache)
    print("Cached Image Path " + image_path)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    cv2.imwrite(image_path, image)
    print("Written Image Path " + image_path)
    return image_path


def cache_video_cover(db_dir: str, cache: str, vid_path: str) -> str:
    vid_name = vid_path[vid_path.rfind("/")+1:vid_path.rfind(".")]
    image_path = db_dir + cache + "/" + vid_name + ".jpg"
    if os.path.exists(image_path):
        print(vid_path + " exists")
        return image_path

    print("cache_video_cover of " + vid_path)
    try:
        video = cv2.VideoCapture(vid_path)
    except:
        return "unknown"

    try:
        total_frames = video.get(cv2.CAP_PROP_FRAME_COUNT)
    except:
        print("cannot get center")
        return "unknown"

    mid_frame = int(total_frames/3)
    print(mid_frame, "/", total_frames)

    video.set(cv2.CAP_PROP_POS_FRAMES, mid_frame)
    ret, frame = video.read()
    print(ret)

    if not os.path.exists(db_dir + cache):
        os.mkdir(db_dir + cache)
    print("Cached Image Path " + image_path)
    cv2.imwrite(image_path, frame)
    print("Path written " + image_path)
    video.release()
    del video
    return image_path


def cache_audio_cover(db_dir: str, cache: str, audio_path) -> str:
    audio_name = audio_path[audio_path.rfind("/")+1:audio_path.rfind(".")]
    image_path = db_dir + cache + "/" + audio_name + ".jpg"
    if os.path.exists(image_path):
        print(audio_path + " exists")
        return image_path

    print("cache_audio_cover of " + audio_path)
    try:
        audio = TinyTag.get(audio_path, image=True)
    except:
        print("Couldn't Get Metadata")
        return "unknown"

    cover_data = audio.images.any
    if cover_data is None:
        print("No Images")
        return "unknown"
    print("cover found")

    nparr = np.frombuffer(cover_data.data, np.uint8)
    del cover_data

    if not os.path.exists(db_dir + cache):
        os.mkdir(db_dir + cache)
    print("Cached Image Path " + image_path)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    cv2.imwrite(image_path, image)
    return image_path


def get_video_resolution(vid_path):
    try:
        video = cv2.VideoCapture(vid_path)
    except:
        return 0, 0
    width = video.get(cv2.CAP_PROP_FRAME_WIDTH)  # float `width`
    height = video.get(cv2.CAP_PROP_FRAME_HEIGHT)  # float `height`
    res = (int(width), int(height))
    return res


def get_video_metadata(vid_path):
    print("Get " + vid_path)
    try:
        vid = TinyTag.get(vid_path)
    except:
        print("Couldn't get Metadata")
        return (None, None, None, None)
    print("Got " + vid_path)

    output = (vid.title, vid.artist, vid.year, vid.genre)
    print(output)

    return output


def get_audio_metadata(filepath):
    print("Get " + filepath)
    vid = TinyTag.get(filepath)
    print("Got " + filepath)

    output = (vid.title, vid.artist, vid.album, str(vid.track), vid.year, vid.genre)
    print(output)

    return output


def get_image_resolution(img_path):
    # print("get img res")
    res = (0, 0)
    try:
        image = cv2.imread(img_path)
        # print("read")
        shape = image.shape
        # print("unwrap")
        res = (int(shape[1]), int(shape[0]))
    except:
        # print(img_path)
        # print("get img res failed: " + str(res))
        return res
    return res


def get_image_release(img_path) -> int:
    # print("get img release")
    dt = None
    try:
        with open(img_path, 'rb') as binary:
            img: Exif = Exif(binary)
        dt = img.datetime
    except:
        return 0
    if not img.has_exif:
        return 0

    # print("opened")
    print(dt)
    return int(dt[:4])


def get_image_binary(img_path):
    print("get image binary: ", img_path)
    try:
        img = cv2.imread(img_path, cv2.IMREAD_COLOR)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        return img
    except:
        print("failed opencv")
    return None
