import argparse
import os
import tempfile
from datetime import datetime
import requests
from pydub import AudioSegment

# AivisSpeechエンジンのベースURL
ENGINE_BASE_URL = "http://localhost:10101"


def get_speaker_id():
    """話者一覧を取得し、最初の話者の最初のスタイルIDを返す"""
    try:
        response = requests.get(f"{ENGINE_BASE_URL}/speakers", timeout=10)
        response.raise_for_status()
        speakers = response.json()

        if not speakers:
            raise ValueError("話者が登録されていません")

        # 最初の話者の最初のスタイルIDを取得
        first_speaker = speakers[0]
        if not first_speaker.get("styles"):
            raise ValueError("話者にスタイルが登録されていません")

        speaker_id = first_speaker["styles"][0]["id"]
        speaker_name = first_speaker['name']
        style_name = first_speaker['styles'][0]['name']
        print(f"使用する話者ID: {speaker_id} ({speaker_name} - {style_name})")
        return speaker_id
    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"AivisSpeechエンジンに接続できません: {e}")


def create_audio_query(text, speaker_id):
    """AudioQueryを作成する"""
    try:
        response = requests.post(
            f"{ENGINE_BASE_URL}/audio_query",
            params={"text": text, "speaker": speaker_id},
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"AudioQueryの作成に失敗しました: {e}")


def synthesize_speech(audio_query, speaker_id, speed_scale=1.0):
    """音声合成を実行してWAVファイルを生成する"""
    # AudioQueryに話者速度を設定
    audio_query["speedScale"] = speed_scale

    try:
        response = requests.post(
            f"{ENGINE_BASE_URL}/synthesis",
            params={"speaker": speaker_id},
            json=audio_query,
            timeout=60
        )
        response.raise_for_status()
        return response.content
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"音声合成に失敗しました: {e}")


def generate_unique_filename():
    """一意のファイル名を生成する"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"output_{timestamp}.wav"


def convert_to_stereo(wav_data, output_path):
    """WAVデータをステレオに変換して保存する"""
    # 一時ファイルに保存
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
        temp_file.write(wav_data)
        temp_path = temp_file.name

    try:
        # pydubで読み込み
        audio = AudioSegment.from_wav(temp_path)

        # モノラルならステレオ化
        if audio.channels == 1:
            audio_stereo = AudioSegment.from_mono_audiosegments(audio, audio)
        else:
            audio_stereo = audio

        # ステレオWAVファイルとして出力
        audio_stereo.export(output_path, format="wav")
        print(f"変換完了: {output_path}")
    finally:
        # 一時ファイルを削除
        if os.path.exists(temp_path):
            os.remove(temp_path)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "AivisSpeechエンジンを使用して音声を合成し、"
            "ステレオWAVファイルとして出力します"
        )
    )
    parser.add_argument(
        "-t", "--text",
        required=True,
        help="音声合成するテキスト"
    )
    parser.add_argument(
        "-s", "--speed",
        type=float,
        default=1.0,
        help="話者速度（デフォルト: 1.0、範囲: 0.5-2.0）"
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="出力ファイル名（未指定の場合はoutputフォルダに一意の名称で保存）"
    )

    args = parser.parse_args()

    # 話者速度の範囲チェック
    if not 0.5 <= args.speed <= 2.0:
        print("エラー: 話者速度は0.5から2.0の範囲で指定してください")
        return 1

    # 出力ファイル名が未指定の場合は一意の名称を生成
    if args.output is None:
        output_dir = "output"
        os.makedirs(output_dir, exist_ok=True)
        filename = generate_unique_filename()
        output_path = os.path.join(output_dir, filename)
    else:
        output_path = args.output

    try:
        # 話者IDを取得
        speaker_id = get_speaker_id()

        # AudioQueryを作成
        print(f"テキスト: {args.text}")
        print("AudioQueryを作成中...")
        audio_query = create_audio_query(args.text, speaker_id)

        # 音声合成を実行
        print(f"話者速度: {args.speed}")
        print("音声合成を実行中...")
        wav_data = synthesize_speech(audio_query, speaker_id, args.speed)

        # ステレオに変換して保存
        print("ステレオに変換中...")
        convert_to_stereo(wav_data, output_path)

        return 0
    except (ConnectionError, RuntimeError, ValueError) as e:
        print(f"エラー: {e}")
        return 1
    except Exception as e:
        print(f"予期しないエラーが発生しました: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
