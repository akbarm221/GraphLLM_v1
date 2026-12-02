"""Antarmuka Streamlit untuk Chatbot WDB."""

import streamlit as st
from neo4j.exceptions import ServiceUnavailable, SessionExpired

from chatbot_logic import (
    KonfigurasiBelumLengkap,
    KueriDitolak,
    inisialisasi_bot,
    jawab_pertanyaan,
    mode_debug_aktif,
    ringkas_error,
)


CONTOH_PERTANYAAN = (
    "Lokasi Ramsar apa saja yang tercatat dalam arsip WDB?",
    "Mamalia apa saja yang pernah tercatat di Taman Nasional Berbak?",
    "Habitat apa saja yang tercatat di Pulau Rambut?",
)


@st.cache_resource
def siapkan_chatbot():
    """Gunakan kembali koneksi dan rangkaian LLM saat Streamlit memuat ulang."""
    return inisialisasi_bot()


def tampilkan_pembuka():
    with st.chat_message("assistant"):
        st.markdown(
            "Halo! Saya bisa membantu Anda menelusuri catatan historis "
            "Wetland Database (WDB) untuk delapan lokasi Ramsar.\n\n"
            "Anda bisa mencari informasi lokasi, status kawasan, habitat, "
            "pengamatan satwa, survei, kondisi fisik, dan pustaka. "
            "Informasi yang tersedia bisa berbeda untuk tiap lokasi.\n\n"
            "Pilih contoh di bawah atau tulis pertanyaan Anda sendiri."
        )
        for nomor, contoh in enumerate(CONTOH_PERTANYAAN, start=1):
            if st.button(contoh, key=f"contoh_{nomor}"):
                st.session_state["masukan_chat"] = contoh


def tampilkan_isi_pesan(pesan, tampil_debug):
    if pesan.get("error"):
        st.error(pesan["content"])
    else:
        st.markdown(pesan["content"])

    if tampil_debug and pesan.get("steps"):
        with st.expander("Kueri dan hasil database"):
            st.json(pesan["steps"])


def buat_balasan(cypher_chain, qa_chain, graph, pertanyaan, boleh_debug):
    try:
        hasil = jawab_pertanyaan(cypher_chain, qa_chain, graph, pertanyaan)
    except KueriDitolak as error:
        pesan = str(error)
    except (ServiceUnavailable, SessionExpired) as error:
        print(
            f"[KONEKSI NEO4J GAGAL] {type(error).__name__}; percobaan baca berakhir.",
            flush=True,
        )
        pesan = (
            "Koneksi ke database belum berhasil setelah percobaan ulang. "
            "Coba lagi beberapa saat lagi."
        )
    except Exception:
        pesan = (
            "Pertanyaan belum berhasil diproses. "
            "Coba perjelas pertanyaan atau coba kembali."
        )
    else:
        return {
            "role": "assistant",
            "content": hasil["result"],
            "steps": hasil.get("intermediate_steps", []) if boleh_debug else [],
        }

    return {"role": "assistant", "content": pesan, "error": True}


def main():
    st.set_page_config(page_title="Chatbot WDB", page_icon="🌿", layout="wide")
    st.title("🌿 Chatbot WDB")
    st.caption("Pencarian arsip lahan basah tentang lokasi terpilih, satwa, habitat, dan referensi.")

    with st.sidebar.popover("Panduan penggunaan", width="stretch"):
        st.markdown(
            "1. Ketik pertanyaan dalam bahasa Indonesia di kolom chat "
            "atau pilih salah satu contoh di halaman awal.\n"
            "2. Sebutkan nama kawasan dan informasi yang dicari. "
            "Tambahkan tahun atau kelompok satwa jika diperlukan.\n"
            "3. Tulis pertanyaan lanjutan secara lengkap. "
            "Chatbot memproses setiap pertanyaan secara mandiri.\n\n"
            "Jawaban mengikuti catatan historis yang tersedia dalam arsip WDB."
        )

    try:
        cypher_chain, qa_chain, graph = siapkan_chatbot()
        skema = graph.schema
    except KonfigurasiBelumLengkap as error:
        st.error(str(error))
        return
    except Exception as error:
        print(f"[INISIALISASI GAGAL] {ringkas_error(error)}", flush=True)
        st.error("Koneksi belum berhasil. Periksa pengaturan Neo4j dan layanan LLM.")
        return

    st.sidebar.success("Terhubung ke Neo4j")
    boleh_debug = mode_debug_aktif()
    tampil_debug = boleh_debug and st.sidebar.checkbox("Tampilkan kueri dan hasil database")
    if tampil_debug:
        with st.sidebar.expander("Skema graf"):
            st.text(skema)

    riwayat = st.session_state.setdefault("messages", [])
    if st.sidebar.button("Hapus riwayat percakapan"):
        riwayat.clear()
        st.session_state["masukan_chat"] = ""

    pembuka = st.empty()
    if not riwayat:
        with pembuka.container():
            tampilkan_pembuka()

    for pesan in riwayat:
        with st.chat_message(pesan["role"]):
            tampilkan_isi_pesan(pesan, tampil_debug)

    pertanyaan = st.chat_input("Tulis pertanyaan Anda tentang WDB", key="masukan_chat")
    if not pertanyaan or not pertanyaan.strip():
        return

    pertanyaan = pertanyaan.strip()
    pembuka.empty()
    pesan_pengguna = {"role": "user", "content": pertanyaan}
    riwayat.append(pesan_pengguna)
    with st.chat_message("user"):
        tampilkan_isi_pesan(pesan_pengguna, tampil_debug)

    # Riwayat digunakan untuk tampilan. Logika menerima pertanyaan saat ini.
    with st.chat_message("assistant"):
        with st.spinner("Mencari informasi dalam arsip WDB..."):
            balasan = buat_balasan(cypher_chain, qa_chain, graph, pertanyaan, boleh_debug)
        tampilkan_isi_pesan(balasan, tampil_debug)
    riwayat.append(balasan)


if __name__ == "__main__":
    main()
