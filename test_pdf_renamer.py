"""Offline smoke tests; no extra dependencies apart from pypdf."""
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from PDF_Renamer import (
    classify, extract_year, read_pdf, make_preview, FORMATS,
    pdf_files, safe_rename, validate_filename, validate_pattern,
    ensure_extension, Paper,
)

def make_pdf(path, lines, title=None):
    """Create a text PDF with Helvetica; no external fixture or network needed."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font=DictionaryObject({
        NameObject("/Type"):NameObject("/Font"),
        NameObject("/Subtype"):NameObject("/Type1"),
        NameObject("/BaseFont"):NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")]=DictionaryObject({
        NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})
    })
    commands=[]
    y=745
    for size, line in lines:
        escaped=line.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
        commands.append(f"BT /F1 {size} Tf 1 0 0 1 40 {y} Tm ({escaped}) Tj ET")
        y-=size+10
    stream=DecodedStreamObject()
    stream.set_data("\n".join(commands).encode("latin-1"))
    page[NameObject("/Contents")]=writer._add_object(stream)
    if title:
        writer.add_metadata({"/Title":title})
    with path.open("wb") as f:
        writer.write(f)

class PDFRenamerTests(unittest.TestCase):
    def test_journal_pdf(self):
        title="Benchmarking dataset for leak detection and localization in water distribution systems"
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"article.pdf"
            make_pdf(path,[(12,"Scientific Data (2023)"),(20,title),
                           (10,"Published: 21 March 2023"),(10,"DOI: 10.1038/s41597-023-11111-x"),
                           (11,"Abstract"),(10,"We present a dataset for leak detection."),
                           (11,"Introduction"),(10,"Experiments and analysis."),
                           (11,"References"),(10,"A reference.")],title)
            p=read_pdf(path)
            self.assertEqual((p.mark,p.kind,p.year,p.title),("O","학술지 논문","2023",title),p)
            self.assertEqual(make_preview(p,FORMATS),"(2023)"+title+".pdf")

    def test_title_without_metadata(self):
        title="Vibration measurement of industrial steam control valves"
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"article.pdf"
            make_pdf(path,[(11,"Journal of Mechanical Studies (2025)"),(22,title),
                          (11,"Jane Sample"),(10,"Department of Engineering"),
                          (11,"Abstract"),(10,"We measure noise and vibration."),
                          (11,"Keywords: steam valve"),(11,"References")])
            p=read_pdf(path)
            self.assertEqual((p.mark,p.title,p.year),("O",title,"2025"),p)

    def test_korean_thesis_rules(self):
        title="완전연성 FSI해석 기반의 방향타 Lock-in 규명 및 수중방사소음 저감 설계 연구"
        p=classify(["박사학위논문\n"+title+"\n2025년 2월\n서울대학교 대학원\n지도교수 홍길동"],"")
        p.title=title
        p.year=extract_year(["2025년 2월"],p.group)
        self.assertEqual((p.mark,p.kind,p.degree,p.university),("O","국내 박사","박사","서울대"))
        self.assertEqual(make_preview(p,FORMATS),"(2025,박사,서울대)"+title+".pdf")
        p=classify(["A Master's Thesis\nSubmitted in partial fulfillment of the requirements for the degree of Master of Science\nKorea Maritime and Ocean University"],"")
        self.assertEqual((p.kind,p.degree,p.university),("국내 석사","석사","한국해양대"))

    def test_foreign_thesis_pdf(self):
        title="Flow induced vibration of steam regulating valves"
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"thesis.pdf"
            make_pdf(path,[(12,"Doctoral Dissertation"),(22,title),
                           (11,"A dissertation submitted in partial fulfillment of the requirements"),
                           (11,"for the degree of Doctor of Philosophy"),
                           (11,"University of Example"),(12,"May 2025")],title)
            p=read_pdf(path)
            self.assertEqual((p.mark,p.kind,p.degree,p.year,p.title),("O","해외 박사","PhD","2025",title),p)
            self.assertEqual(make_preview(p,FORMATS),"(2025,PhD)"+title+".pdf")

    def test_conference(self):
        p=classify(["Proceedings of International Conference on Marine Engineering\nAbstract\nMeasurements.\nDOI: 10.1111/example\nKeywords: vibration"],"References\nCitation.")
        self.assertEqual((p.mark,p.kind),("O","학술대회논문"))

    def test_plain_broken_scan_and_subfolder(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            plain=folder/"manual.PDF"
            broken=folder/"broken.pdf"
            blank=folder/"scan.pdf"
            other=folder/"note.txt"
            sub=folder/"sub";sub.mkdir()
            make_pdf(plain,[(18,"User Manual"),(10,"Read these safety instructions before operating the device.")])
            broken.write_bytes(b"this is not a pdf")
            other.write_text("text")
            make_pdf(blank,[])
            make_pdf(sub/"hidden.pdf",[(18,"Other file")])
            self.assertEqual({p.name for p in pdf_files(folder)},{"manual.PDF","broken.pdf","scan.pdf"})
            self.assertEqual(read_pdf(plain).kind,"일반문서")
            self.assertEqual(read_pdf(broken).kind,"인식 불가")
            self.assertEqual(read_pdf(blank).kind,"인식 불가")

    def test_filename_safety(self):
        p=Paper("학술지 논문","O",year="2024",title="A study: prediction / validation?")
        self.assertEqual(make_preview(p,FORMATS),"(2024)A study - prediction - validation.pdf")
        self.assertEqual(make_preview(Paper("학술지 논문","O",year="",title="Missing year"),FORMATS),"")
        self.assertEqual(ensure_extension("example.pdf",".PDF"),"example.PDF")
        for invalid in ("CON.pdf","../bad.pdf","bad?.pdf","bad .pdf","test"):
            self.assertTrue(validate_filename(invalid),invalid)
        with self.assertRaises(ValueError):
            validate_pattern("{university}{title}","normal")
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.pdf";dst=Path(d)/"target.pdf"
            src.write_bytes(b"source");dst.write_bytes(b"target")
            with self.assertRaises(FileExistsError):
                safe_rename(src,dst)
            self.assertEqual(src.read_bytes(),b"source")
            self.assertEqual(dst.read_bytes(),b"target")
            dst.unlink()
            safe_rename(src,dst)
            self.assertFalse(src.exists())
            self.assertEqual(dst.read_bytes(),b"source")

if __name__=="__main__":
    unittest.main(verbosity=2)
