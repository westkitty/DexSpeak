"""
Text Chunking for TTS
=====================
Splits long text into manageable chunks for TTS providers with duration limits.
"""

import re
from typing import List

def chunk_text(text: str, max_chars: int = 400) -> List[str]:
    """
    Split text into chunks at natural boundaries.
    
    Targeting 20-25 seconds of speech (roughly 400 chars).
    Priority: Paragraphs > Sentences > Phrases > Words.
    """
    if not text:
        return []
    
    if len(text) <= max_chars:
        return [text.strip()]
    
    chunks = []
    
    # 1. Split into paragraphs first
    paragraphs = text.split('\n\n')
    
    current_chunk = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
            
        # If the whole paragraph fits, add it
        if len(current_chunk) + len(para) <= max_chars:
            current_chunk = (current_chunk + "\n\n" + para).strip()
        else:
            # Paragraph is too big or current chunk is nearly full
            # Flush current chunk if it exists
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""
            
            # If the paragraph itself is too big, split it further
            if len(para) > max_chars:
                sentences = re.split(r'([.!?]+[\s\n]+)', para)
                # re.split with groups keeps the delimiters
                
                temp_sent_chunk = ""
                for i in range(0, len(sentences), 2):
                    sent = sentences[i]
                    delim = sentences[i+1] if i+1 < len(sentences) else ""
                    full_sent = (sent + delim).strip()
                    
                    if not full_sent:
                        continue
                        
                    if len(temp_sent_chunk) + len(full_sent) <= max_chars:
                        temp_sent_chunk = (temp_sent_chunk + " " + full_sent).strip()
                    else:
                        if temp_sent_chunk:
                            chunks.append(temp_sent_chunk)
                        
                        # If a single sentence is still too big, hard split on words
                        if len(full_sent) > max_chars:
                            words = full_sent.split(' ')
                            word_chunk = ""
                            for word in words:
                                if len(word_chunk) + len(word) <= max_chars:
                                    word_chunk = (word_chunk + " " + word).strip()
                                else:
                                    if word_chunk:
                                        chunks.append(word_chunk)
                                    word_chunk = word
                            temp_sent_chunk = word_chunk
                        else:
                            temp_sent_chunk = full_sent
                
                if temp_sent_chunk:
                    current_chunk = temp_sent_chunk
            else:
                current_chunk = para
                
    if current_chunk:
        chunks.append(current_chunk)

    # Ensure tags are not split across chunks
    fixed: List[str] = []
    buffer = ""
    for chunk in chunks:
        if buffer:
            chunk = f"{buffer} {chunk}".strip()
            buffer = ""
        open_idx = chunk.rfind("[")
        close_idx = chunk.rfind("]")
        if open_idx > close_idx:
            buffer = chunk[open_idx:].strip()
            chunk = chunk[:open_idx].strip()
        if chunk:
            fixed.append(chunk)
    if buffer:
        fixed.append(buffer)

    return fixed
