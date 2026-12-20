                                f"""
                                <table style="
                                    width:100%;
                                    border-collapse:collapse;
                                    font-size:14px;
                                    line-height:1.4;
                                ">
                                    <tr style="background:#F8FAFC;">
                                        <th align="left" style="padding:12px;border:1px solid #E5E7EB;">Informasi</th>
                                        <th align="left" style="padding:12px;border:1px solid #E5E7EB;">Nilai</th>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">📅 Update</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">{TODAY}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">📍 Total Titik</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">{stats['total']:,}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">📁 File</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">{github_path}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">☁️ Status</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">GitHub berhasil diperbarui</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">🌿 Branch</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">{html.escape(str(branch))}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">📂 Repository</td>
                                        <td style="padding:12px;border:1px solid #E5E7EB;">{html.escape(str(repo))}</td>
                                    </tr>
                                </table>
                                """,
                                unsafe_allow_html=True,
                            )
                        else:
                            st.error(
                                f"Publikasi gagal: {response.status_code} - "
                                f"{response.text}"
                            )

                    except KeyError as exc:
                        st.error(
                            f"Konfigurasi Secret GitHub {exc} belum tersedia. "
                            "Periksa pengaturan Secrets di Streamlit."
                        )
                    except requests.RequestException as exc:
                        st.error(f"Terjadi kendala koneksi ke GitHub: {exc}")
                    except Exception as exc:
                        st.error(f"Terjadi kesalahan saat publikasi: {exc}")
                else:
                    st.info(
                        "File berhasil dibuat. Pilih **Publikasikan ke GitHub** "
                        "jika ingin memperbarui file di repository."
                    )
