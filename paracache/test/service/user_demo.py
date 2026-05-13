from paracache.graph.paracache_graph import ParaCacheGraph

if __name__ == "__main__":
    graph = ParaCacheGraph()
    input_data = {
        "upload_files": [
            "eval/database/input_files/example1.pdf",
            "eval/database/input_files/example2.pdf",
        ],
        "user_query": "I want to rotate these two PDFs each by 90 degrees. Then merge these two rotated PDFs into one.",
        "target_tool_names": ["rotate_pdf", "merge_pdfs"],
        "output_folder_path": "paracache/test/service/test_result"
    }

    graph.run(input_data=input_data)