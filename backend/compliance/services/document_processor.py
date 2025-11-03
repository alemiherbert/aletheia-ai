"""
Document Processing Service.

Handles PDF ingestion, text extraction, section detection,
and metadata extraction for mining exploration reports.
"""
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import hashlib

logger = logging.getLogger(__name__)


@dataclass
class DocumentSection:
    """Represents a section in the document."""
    title: str
    level: int
    start_page: int
    end_page: Optional[int]
    text: str
    subsections: List['DocumentSection']


@dataclass
class ExtractedMetadata:
    """Metadata extracted from document."""
    title: Optional[str]
    author: Optional[str]
    date: Optional[str]
    competent_person: Optional[str]
    project_name: Optional[str]
    location: Optional[str]
    mineral_type: Optional[str]
    total_pages: int
    word_count: int
    has_tables: bool
    table_count: int
    has_figures: bool
    figure_count: int
    sections: List[str]


class DocumentProcessor:
    """
    Processes mining exploration report documents.
    
    Extracts text, detects sections, extracts metadata,
    and prepares document for compliance analysis.
    """
    
    def __init__(self):
        """Initialize document processor."""
        self.section_patterns = [
            # Common section headings in mining reports
            r'^(\d+\.?\s+)?Table of Contents',
            r'^(\d+\.?\s+)?Executive Summary',
            r'^(\d+\.?\s+)?Introduction',
            r'^(\d+\.?\s+)?Competent Person',
            r'^(\d+\.?\s+)?Property Description',
            r'^(\d+\.?\s+)?Geology',
            r'^(\d+\.?\s+)?Exploration',
            r'^(\d+\.?\s+)?Sampling',
            r'^(\d+\.?\s+)?QA/?QC',
            r'^(\d+\.?\s+)?Data Verification',
            r'^(\d+\.?\s+)?Mineral Resources?',
            r'^(\d+\.?\s+)?Ore Reserves?',
            r'^(\d+\.?\s+)?Mining Methods?',
            r'^(\d+\.?\s+)?Metallurgical',
            r'^(\d+\.?\s+)?Environmental',
            r'^(\d+\.?\s+)?Social',
            r'^(\d+\.?\s+)?Legal',
            r'^(\d+\.?\s+)?References?',
            r'^(\d+\.?\s+)?Appendix',
        ]
    
    def process_document(
        self,
        file_path: str,
        extract_tables: bool = True,
        detect_sections: bool = True
    ) -> Tuple[str, ExtractedMetadata]:
        """
        Process a document file.
        
        Args:
            file_path: Path to the document file
            extract_tables: Whether to extract table information
            detect_sections: Whether to detect document sections
            
        Returns:
            Tuple of (full_text, metadata)
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")
        
        # Extract text based on file type
        if file_path.suffix.lower() == '.pdf':
            full_text = self._extract_pdf_text(file_path)
        elif file_path.suffix.lower() in ['.doc', '.docx']:
            full_text = self._extract_word_text(file_path)
        elif file_path.suffix.lower() == '.txt':
            full_text = self._extract_plain_text(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_path.suffix}")
        
        # Extract metadata
        metadata = self._extract_metadata(full_text, file_path)
        
        # Detect sections if requested
        if detect_sections:
            sections = self._detect_sections(full_text)
            metadata.sections = [s.title for s in sections]
        
        # Detect tables if requested
        if extract_tables:
            metadata.has_tables, metadata.table_count = self._detect_tables(full_text)
        
        return full_text, metadata
    
    def _extract_pdf_text(self, file_path: Path) -> str:
        """Extract text from PDF file."""
        try:
            # Try using PyPDF2 first (lightweight)
            import PyPDF2
            
            text_parts = []
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text_parts.append(page.extract_text())
            
            return '\n\n'.join(text_parts)
        
        except ImportError:
            logger.warning("PyPDF2 not installed, trying pdfplumber")
            
            try:
                import pdfplumber
                
                text_parts = []
                with pdfplumber.open(file_path) as pdf:
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            text_parts.append(text)
                
                return '\n\n'.join(text_parts)
            
            except ImportError:
                logger.error("No PDF library available (install PyPDF2 or pdfplumber)")
                raise ImportError(
                    "PDF processing requires PyPDF2 or pdfplumber. "
                    "Install with: pip install PyPDF2 or pip install pdfplumber"
                )
    
    def _extract_word_text(self, file_path: Path) -> str:
        """Extract text from Word document."""
        try:
            import docx
            
            doc = docx.Document(file_path)
            text_parts = [paragraph.text for paragraph in doc.paragraphs]
            return '\n\n'.join(text_parts)
        
        except ImportError:
            logger.error("python-docx not installed")
            raise ImportError(
                "Word document processing requires python-docx. "
                "Install with: pip install python-docx"
            )
    
    def _extract_plain_text(self, file_path: Path) -> str:
        """Extract text from plain text file."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    
    def _extract_metadata(self, text: str, file_path: Path) -> ExtractedMetadata:
        """Extract metadata from document text."""
        metadata = ExtractedMetadata(
            title=None,
            author=None,
            date=None,
            competent_person=None,
            project_name=None,
            location=None,
            mineral_type=None,
            total_pages=0,
            word_count=len(text.split()),
            has_tables=False,
            table_count=0,
            has_figures=False,
            figure_count=0,
            sections=[]
        )
        
        # Extract title (usually in first 1000 characters)
        metadata.title = self._extract_title(text[:1000])
        
        # Extract dates
        metadata.date = self._extract_date(text[:2000])
        
        # Extract competent person
        metadata.competent_person = self._extract_competent_person(text)
        
        # Extract project name
        metadata.project_name = self._extract_project_name(text[:2000])
        
        # Extract location
        metadata.location = self._extract_location(text[:2000])
        
        # Extract mineral type
        metadata.mineral_type = self._extract_mineral_type(text)
        
        # Estimate page count (rough heuristic)
        metadata.total_pages = max(1, len(text) // 3000)
        
        # Detect figures
        metadata.has_figures, metadata.figure_count = self._detect_figures(text)
        
        return metadata
    
    def _extract_title(self, text_sample: str) -> Optional[str]:
        """Extract document title."""
        lines = text_sample.split('\n')
        
        # Look for lines in title case or all caps at the beginning
        for line in lines[:10]:
            line = line.strip()
            if len(line) > 10 and len(line) < 200:
                if line.isupper() or line.istitle():
                    return line
        
        return None
    
    def _extract_date(self, text_sample: str) -> Optional[str]:
        """Extract report date."""
        # Common date patterns
        date_patterns = [
            r'\b(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b',
            r'\b(\d{4}[-/]\d{1,2}[-/]\d{1,2})\b',
            r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b',
            r'\b\d{1,2}\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text_sample, re.IGNORECASE)
            if match:
                return match.group(0)
        
        return None
    
    def _extract_competent_person(self, text: str) -> Optional[str]:
        """Extract competent person name."""
        # Look for "Competent Person:" or similar
        patterns = [
            r'Competent Person[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            r'Prepared by[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            r'Author[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text[:5000], re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_project_name(self, text_sample: str) -> Optional[str]:
        """Extract project name."""
        patterns = [
            r'Project[:\s]+([A-Z][^\n]{10,100})',
            r'Property[:\s]+([A-Z][^\n]{10,100})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text_sample, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_location(self, text_sample: str) -> Optional[str]:
        """Extract project location."""
        # Look for country names and common location indicators
        patterns = [
            r'(?:located|situated)\s+(?:in|at|near)\s+([A-Z][^\n]{10,100})',
            r'Location[:\s]+([A-Z][^\n]{10,100})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text_sample, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_mineral_type(self, text: str) -> Optional[str]:
        """Extract mineral/commodity type."""
        # Common minerals
        minerals = [
            'gold', 'copper', 'silver', 'platinum', 'palladium',
            'iron', 'coal', 'diamond', 'lithium', 'cobalt',
            'nickel', 'zinc', 'lead', 'uranium', 'rare earth'
        ]
        
        text_lower = text[:10000].lower()
        
        found_minerals = []
        for mineral in minerals:
            if mineral in text_lower:
                found_minerals.append(mineral)
        
        return ', '.join(found_minerals) if found_minerals else None
    
    def _detect_sections(self, text: str) -> List[DocumentSection]:
        """Detect document sections."""
        sections = []
        lines = text.split('\n')
        
        current_section = None
        current_text = []
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # Check if line is a section heading
            is_heading = False
            for pattern in self.section_patterns:
                if re.match(pattern, line_stripped, re.IGNORECASE):
                    is_heading = True
                    
                    # Save previous section
                    if current_section:
                        current_section.text = '\n'.join(current_text)
                        sections.append(current_section)
                    
                    # Start new section
                    current_section = DocumentSection(
                        title=line_stripped,
                        level=1,
                        start_page=i // 50,  # Rough page estimate
                        end_page=None,
                        text='',
                        subsections=[]
                    )
                    current_text = []
                    break
            
            if not is_heading and current_section:
                current_text.append(line)
        
        # Add final section
        if current_section:
            current_section.text = '\n'.join(current_text)
            sections.append(current_section)
        
        return sections
    
    def _detect_tables(self, text: str) -> Tuple[bool, int]:
        """Detect tables in text."""
        # Look for table indicators
        table_patterns = [
            r'Table\s+\d+',
            r'\|[^\|]+\|[^\|]+\|',  # Markdown tables
            r'[-+]{3,}',  # Table borders
        ]
        
        table_count = 0
        for pattern in table_patterns:
            matches = re.findall(pattern, text)
            table_count += len(matches)
        
        has_tables = table_count > 0
        
        # Heuristic: divide by 3 to estimate actual table count
        estimated_count = max(1, table_count // 3) if has_tables else 0
        
        return has_tables, estimated_count
    
    def _detect_figures(self, text: str) -> Tuple[bool, int]:
        """Detect figures in text."""
        figure_pattern = r'Figure\s+\d+'
        matches = re.findall(figure_pattern, text, re.IGNORECASE)
        
        figure_count = len(set(matches))  # Unique figures
        has_figures = figure_count > 0
        
        return has_figures, figure_count
    
    def calculate_file_hash(self, file_path: str) -> str:
        """Calculate SHA-256 hash of file."""
        sha256_hash = hashlib.sha256()
        
        with open(file_path, 'rb') as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        return sha256_hash.hexdigest()
