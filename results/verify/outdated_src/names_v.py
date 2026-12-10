"""Name-level verdicts (my own classification after reading every row); quotes are pulled mechanically."""
import json, sys, re
from collections import Counter
sys.path.insert(0, '/Users/hong-gihyeon/dev/law/scripts')
import classify_names as C
from verdicts import R
ROOT = '/Users/hong-gihyeon/dev/law'
rows = json.load(open(ROOT + '/results/api_unresolved.json'))
DL = json.load(open('/private/tmp/claude-501/s/563675418272/deem_lines.json'))
DL['국유재산의 현물출자에 관한 법률'] = ['001598', '09401', '② 이 법 시행 당시 다른 법령에서 종전의 「국유재산법」이나 「국유재산의 현물출자에 관한 법률」 및 그 규정을 인용한 경우에 이 법 가운데 그에 해당하는 규정이 있으면 종전의 규정을 갈음하여']
DL['임대주택법'] = ['000243', '13499', '제16조(다른 법령과의 관계) 이 법 시행 당시 다른 법령에서 종전의 「임대주택법」 또는 그 규정을 인용하고 있는 경우 이 법 중 그에 해당하는 규정이 있는 경우에는']

T = 'not_an_act'
# name -> (class, grade, family, successor, successor_id, renaming_act, evidence)
M = {
 '1994년도 관세 및 무역에 관한 일반협정': (T,'excluded','none','','','','GATT 1994 — 조약'),
 '건설기술관리법': ('renamed_deemed','probable','outdated','건설기술 진흥법','001807','법률 제11794호(2013.5.22 전부개정ㆍ개명)','부칙 제26조 의제'),
 '고령자고용촉진법': ('renamed_deemed','probable','outdated','고용상 연령차별금지 및 고령자고용촉진에 관한 법률','000121','법률 제8962호(2008.3.21)','부칙 제3조 의제'),
 '고문 및 그 밖의 잔혹하거나 비인도적 또는 굴욕적인 대우나 처벌의 방지에 관한 협약': (T,'excluded','none','','','','고문방지협약 — 조약'),
 '공공기관 운영에 관한 법률': ('typo_or_variant','certain','wording','공공기관의 운영에 관한 법률','010375','','법명에서 \'의\' 누락; 이런 법명의 법률은 존재한 적 없음'),
 '공사채 등록법': ('renamed_deemed','probable','outdated','주식ㆍ사채 등의 전자등록에 관한 법률','012514','법률 제14096호(2016.3.22 제정, 2019.9.16 시행; 공사채 등록법 폐지)','폐지ㆍ대체, 부칙 제11조 의제'),
 '공업소유권의 보호를 위한 파리 협약': (T,'excluded','none','','','','파리협약 — 조약'),
 '공유수면관리법': ('renamed_deemed','probable','outdated','공유수면 관리 및 매립에 관한 법률','011186','법률 제10272호(2010.4.15; 공유수면관리법ㆍ공유수면매립법 통합)','폐지ㆍ통합, 부칙 제14조 의제'),
 '공익사업을 위한 토지 등의 취득 및 손실보상에 관한 법률': ('typo_or_variant','certain','wording','공익사업을 위한 토지 등의 취득 및 보상에 관한 법률','009295','','\'보상\'을 \'손실보상\'으로 오기(같은 조 다른 항은 정확)'),
 '공인중개사의 업무 및 부동산 거래신고에 관한 법률': ('renamed_no_deeming','certain','outdated','공인중개사법','001654','법률 제12374호(2014.1.28 개명)','개명법에 의제조항 없음(2016 부동산거래신고법 부칙 제11조 의제는 거래신고 규정만 대상)'),
 '광산보안법': ('renamed_deemed','probable','outdated','광산안전법','001859','법률 제13729호(2016.1.6 개명)','부칙 제7조 의제; 부칙 제6조②가 광업법 일부만 개정'),
 '국가균형발전 특별법': ('renamed_deemed','probable','outdated','지방자치분권 및 지역균형발전에 관한 특별법(현 지방자치분권 및 균형성장에 관한 특별법)','014455','법률 제19430호(2023.6.9 폐지ㆍ통합)','부칙 제22조 의제; 단 인용된 제17조는 2021.8.17 지역산업위기대응법(014138)으로 이관돼 의제 대상 없음(행 등급 certain)'),
 '국가보위에 관한 특별조치법': ('typo_or_variant','certain','wording','국가보위에 관한 특별조치법 제5조제4항에 의한 동원대상지역 내의 토지의 수용ㆍ사용에 관한 특별조치령에 의하여 수용ㆍ사용된 토지의 정리에 관한 특별조치법','001417','','실제 인용대상은 현행 법률 001417; 인용문 중간 닫는 괄호(」) 오기로 1981 폐지(법률 제3470호)된 국가보위법을 인용한 것처럼 보임'),
 '국가정보화 기본법': ('renamed_deemed','probable','outdated','지능정보화 기본법','000028','법률 제17344호(2020.6.9 전부개정ㆍ개명)','부칙 제8조 의제; 조번호 다수 변경(제3조→제2조 등)'),
 '국유재산관리특별회계법': ('repealed','certain','outdated','(일반회계로 통합)','','법률 제7724호(2005.12.14 폐지, 2007.1.1 시행)','의제조항 없음'),
 '국유재산의 현물출자에 관한 법률': ('renamed_deemed','probable','outdated','국유재산법','001598','법률 제9401호(2009.1.30 국유재산법 전부개정으로 흡수ㆍ폐지)','부칙 제11조제2항 의제'),
 '근로자복지기본법': ('renamed_deemed','probable','outdated','근로복지기본법','009252','법률 제10361호(2010.6.4 전부개정ㆍ개명)','부칙 제12조 의제'),
 '근로자직업능력 개발법': ('renamed_deemed','probable','outdated','국민 평생 직업능력 개발법','000117','법률 제18425호(2021.8.17 개명)','부칙 제3조 의제'),
 '기부금품의 모집 및 사용에 관한 법률': ('renamed_deemed','probable','outdated','기부금품의 모집ㆍ사용 및 기부문화 활성화에 관한 법률','001021','법률 제20154호(2024.1.30 개명)','부칙 제2조 의제; 인용 조문(제4조, 제5조제2항ㆍ제3항) 모두 현행 동일'),
 '내수면어업개발촉진법': ('renamed_deemed','probable','outdated','내수면어업법','000385','법률 제6255호(2000.1.28 전부개정ㆍ개명)','부칙 제7조 의제; 유일한 인용 행은 \'법률 제2835호\'를 특정한 의도적 구법 인용'),
 '농수산물 온라인 도매거래 촉진에 관한 법률': ('not_yet_in_force','excluded','none','(공포, 시행 전)','015060','','2027.3.11 시행 예정인 신법 — 구법명 아님'),
 '농수산자조금의 조성 및 운영에 관한 법률': ('typo_or_variant','certain','wording','농수산자조금의 조성 및 운용에 관한 법률','011565','','\'운용\'을 \'운영\'으로 오기'),
 '농어촌 빈집 정비 및 관리에 관한 특별법': ('not_yet_in_force','excluded','none','(공포, 시행 전)','015147','','2027.6.17 시행 예정인 신법'),
 '농어촌발전 특별조치법': ('renamed_deemed','probable','outdated','농업ㆍ농촌 및 식품산업 기본법','001979','법률 제9717호(2009.5.22 폐지ㆍ대체)','부칙 제7조 의제; 어업인 부분은 수산업ㆍ어촌 발전 기본법으로 분리'),
 '농업ㆍ농촌 및 농식품산업 기본법': ('typo_or_variant','certain','wording','농업ㆍ농촌 및 식품산업 기본법','001979','','\'식품산업\'을 \'농식품산업\'으로 오기'),
 '농업에 관한 협정': (T,'excluded','none','','','','WTO 농업협정 — 조약'),
 '대한민국과 미합중국간의 한국노무단의 지위에 관한 협정': (T,'excluded','none','','','','한국노무단 지위협정 — 조약'),
 '대한민국과 아메리카합중국 간의 상호방위조약': (T,'excluded','none','','','','한미상호방위조약 — 조약'),
 'SOFA': (T,'excluded','none','','','','한미 주둔군지위협정(SOFA) 표기 변형 — 조약'),
 '도서개발 촉진법': ('renamed_no_deeming','certain','outdated','섬 발전 촉진법','000998','법률 제17692호(2020.12.22 개명)','개명법에 의제조항 없음; 용어도 도서→섬, 개발대상도서→개발대상섬(지정섬)'),
 '도시계획법': ('renamed_deemed','probable','outdated','국토의 계획 및 이용에 관한 법률','009294','법률 제6655호(2002.2.4 제정, 국토이용관리법ㆍ도시계획법 통합ㆍ폐지)','부칙 제24조 의제'),
 '도축장 구조조정법': ('repealed','certain','outdated','(한시법, 후속법 없음)','','유효기간 2015.12.31 만료','의제조항 없음; 유일한 인용 행은 과거 자금지급 사실을 특정하는 의도적 인용'),
 '문화유산 보존 및 활용에 관한 법률': ('typo_or_variant','certain','wording','문화유산의 보존 및 활용에 관한 법률','001607','','\'의\' 누락(같은 조 다음 호는 정확)'),
 '문화재보호법': ('renamed_deemed','probable','outdated','문화유산의 보존 및 활용에 관한 법률 / 천연기념물ㆍ명승은 자연유산의 보존 및 활용에 관한 법률','001607','법률 제19590호(2023.8.8 개명) / 자연유산법 법률 제19251호(2023.3.21)','부칙 제10조 의제(001607), 부칙 제9조 의제(014410)'),
 '문화적 표현의 다양성 보호와 증진에 관한 협약': (T,'excluded','none','','','','유네스코 문화다양성협약 — 조약'),
 '벤처기업육성에 관한 특별조치법': ('renamed_deemed','probable','outdated','벤처기업육성에 관한 특별법','001471','법률 제19990호(2024 개명)','부칙 제3조 의제'),
 '보조금의 관리에 관한 법률': ('typo_or_variant','certain','wording','보조금 관리에 관한 법률','000729','','\'보조금의 관리\' — 이런 법명은 존재한 적 없음'),
 '보조금의 예산 및 관리에 관한 법률': ('renamed_deemed','probable','outdated','보조금 관리에 관한 법률','000729','법률 제10898호(2011.7.25 개명)','부칙 제5조 의제'),
 '사법경찰관리의 직무를 행할 자와 그 직무범위에 관한 법률': ('renamed_deemed','probable','outdated','사법경찰관리의 직무를 수행할 자와 그 직무범위에 관한 법률','001670','법률 제9109호(2008.6.13 개명)','부칙 제3조 의제'),
 '산업교육진흥 및 산학협력촉진에 관한 법률': ('renamed_deemed','probable','outdated','산업교육진흥 및 산학연협력촉진에 관한 법률','000865','법률 제10907호(2011.7.25 개명)','부칙 제3조 의제'),
 '사회적기업 육성법': (T,'excluded','none','사회적기업 육성법','010365','','파서 오류: 법인세법 제24조 표(박스문자) 안 줄바꿈으로 법명이 끊김; 실제로는 현행 법률 정확 인용'),
 '선박평형수 관리법': ('typo_or_variant','probable','wording','선박평형수(船舶平衡水) 관리법','010601','','공식 법명의 한자 병기 생략 — 오기라기보다 이형 표기'),
 '소음ㆍ진동규제법': ('renamed_deemed','probable','outdated','소음ㆍ진동관리법','000167','법률 제9770호(2009.6.9 개명)','부칙 제7조 의제; 인용된 제13조는 같은 날 삭제돼 2개 행은 대응규정 없음(certain)'),
 '수도권신공항건설 촉진법': ('renamed_deemed','probable','outdated','공항시설법','012522','법률 제14113호(2016.3.29 제정, 수도권신공항건설 촉진법 폐지)','부칙 제18조 의제; 부칙 제4조②로 기본계획 승계'),
 '수목원 조성 및 진흥에 관한 법률': ('renamed_no_deeming','certain','outdated','수목원ㆍ정원의 조성 및 진흥에 관한 법률','009201','법률 제13027호(2015.1.20 개명)','개명법에 의제조항 없음'),
 '수산물품질관리법': ('renamed_deemed','probable','outdated','농수산물 품질관리법','001978','법률 제10885호(2011.7.21 통합ㆍ폐지)','부칙 제20조 의제'),
 '수소경제 및 수소 안전관리에 관한 법률': ('typo_or_variant','certain','wording','수소경제 육성 및 수소 안전관리에 관한 법률','013670','','\'육성\' 누락'),
 '신발전지역 육성을 위한 투자촉진 특별법': ('renamed_deemed','probable','outdated','지역 개발 및 지원에 관한 법률','012067','법률 제12737호(2014.6.3 통합ㆍ폐지)','부칙 제10조 의제, 제3조 지구 승계'),
 '신에너지 및 재생에너지 개발ㆍ이용ㆍ보급 촉진법': ('renamed_deemed','probable','outdated','재생에너지 개발ㆍ이용ㆍ보급 촉진법 (신에너지는 수소경제 육성 및 수소 안전관리에 관한 법률로 이관)','000299','법률 제21462호(2026.3.17 공포, 2026.9.18 시행)','부칙 제26조 의제; 일부 행은 수소법 개정 제21467호 부칙으로 이미 개정(시행일 역전)'),
 '신용정보의 이용 및 보험에 관한 법률': ('typo_or_variant','certain','wording','신용정보의 이용 및 보호에 관한 법률','001540','','\'보호\'를 \'보험\'으로 오기'),
 '어업협정체결에 따른 어업인 등의 지원 및 수산업발전특별법': ('repealed','certain','outdated','(연근해어업의 구조개선 및 지원에 관한 법률 부칙으로 폐지)','011432','법률 제10947호(2011.7.25 공포, 2012.7.26 시행)','의제조항 없음'),
 '여수세계박람회 지원 및 사후활용에 관한 특별법': ('renamed_deemed','probable','outdated','여수세계박람회 기념 및 사후활용에 관한 특별법','010704','법률 제11543호(2012.12.11 전부개정ㆍ개명)','부칙 제8조 \'종전법\' 의제; 인용된 정의 조항은 신법에 없음(행 등급 certain)'),
 '이북5도에 관한 특별조치법': ('renamed_no_deeming','certain','outdated','이북5도 등에 관한 특별조치법','001097','법률 제13291호(2015.5.18 개명)','개명법에 의제조항 없음'),
 '일제강점하 강제동원피해 진상규명 등에 관한 특별법': ('repealed','certain','outdated','대일항쟁기 강제동원 피해조사 및 국외강제동원 희생자 등 지원에 관한 특별법','011169','법률 제10143호(2010.3.22, 부칙 제6조로 폐지)','의제조항 없음; 유일한 인용 행은 흡수법 자신의 의도적 구법 인용'),
 '임대주택법': ('renamed_deemed','probable','outdated','민간임대주택에 관한 특별법','000243','법률 제13499호(2015.8.28 전부개정ㆍ개명)','부칙 제16조 의제; 그러나 인용 7행 모두 부도임대주택특별법 제1조가 \'법률 제13499호로 개정되기 전의 것\'으로 정의한 의도적 구법 인용'),
 '입양특례법': ('renamed_deemed','probable','outdated','국내입양에 관한 특별법','001171','법률 제19555호(2023.7.18 공포, 2025.7.19 시행)','부칙 제19조 의제; 조번호 변경(제11조→제21조, 제16조→제28조)'),
 '잔류성유기오염물질 관리법': ('renamed_deemed','probable','outdated','잔류성오염물질 관리법','010383','법률 제13886호(2016.1.27 개명)','부칙 제5조 의제'),
 '장애인평생교육법': ('not_yet_in_force','excluded','none','(공포, 시행 전)','014971','','2027.5.12 시행 예정인 신법'),
 '저출산ㆍ고령사회기본법': ('renamed_deemed','probable','outdated','인구전략기본법','009933','법률 제21777호(2026.6.9 공포, 2026.9.10 시행)','부칙 제10조 의제; 유일한 행은 부칙 ⑧로 이미 개정'),
 '저탄소 녹색성장 기본법': ('renamed_deemed','probable','outdated','기후위기 대응을 위한 탄소중립ㆍ녹색성장 기본법','014152','법률 제18469호(2021.9.24 제정, 저탄소법 폐지)','부칙 제10조 의제; 인용된 제39조ㆍ제41조(에너지기본계획)는 신법에 대응규정 없어 4행 모두 certain'),
 '전자거래기본법': ('renamed_no_deeming','certain','outdated','전자문서 및 전자거래 기본법','002000','법률 제11461호(2012.6.1 개명)','개명법에 의제조항 없음'),
 '정보격차해소에 관한 법률': ('renamed_deemed','probable','outdated','국가정보화 기본법 → 지능정보화 기본법','000028','법률 제9705호(2009.5.22 국가정보화 기본법 부칙 제2조로 폐지)','부칙 제7조 의제 + 2020 지능정보화 기본법 부칙 제8조 의제(이중 의제)'),
 '정신보건법': ('renamed_deemed','probable','outdated','정신건강증진 및 정신질환자 복지서비스 지원에 관한 법률','000222','법률 제14224호(2016.5.29 전부개정ㆍ개명)','부칙 제21조 의제, 제7조는 열거 조항(축산법 등)에 종전 정의 유지'),
 '주식회사의 외부감사에 관한 법률': ('renamed_deemed','probable','outdated','주식회사 등의 외부감사에 관한 법률','001701','법률 제15022호(2017.10.31 전부개정ㆍ개명)','부칙 제15조 의제; 조번호 대폭 변경'),
 '지방자치분권 및 지역균형발전에 관한 특별법': ('renamed_deemed','probable','outdated','지방자치분권 및 균형성장에 관한 특별법','014455','법률 제21738호(2026.6.2 공포ㆍ시행)','부칙 제4조 의제; 37행 전부가 같은 법 부칙 제3조로 이미 개정됐으나 law.go.kr 현행본(시행일이 더 늦은 선행 공포본)에 미반영 — 전부 already_amended'),
 '지역균형개발 및 지방중소기업 육성에 관한 법률': ('renamed_deemed','probable','outdated','지역 개발 및 지원에 관한 법률 (지방중소기업 부분은 중소기업진흥에 관한 법률)','012067','법률 제12737호(2014.6.3 통합ㆍ폐지)','부칙 제10조 의제, 제4조 지구ㆍ계획 승계'),
 '지역특화발전특구에 대한 규제특례법': ('renamed_deemed','probable','outdated','규제자유특구 및 지역특화발전특구에 관한 규제특례법','009641','법률 제15852호(2018.10.16 개명)','부칙 제2조 의제; 특구 지정 조문 제9조→제11조'),
 '철도의 건설 및 유지관리에 관한 법률': ('typo_or_variant','certain','wording','철도의 건설 및 철도시설 유지관리에 관한 법률','009847','','\'철도시설\' 누락 — 이런 법명의 법률은 존재한 적 없음'),
 '총포ㆍ도검ㆍ화약류 등 단속법': ('renamed_deemed','probable','outdated','총포ㆍ도검ㆍ화약류 등의 안전관리에 관한 법률','001642','법률 제12960호(2015.1.6 개명)','부칙 제6조 의제'),
 '치료감호법': ('renamed_no_deeming','certain','outdated','치료감호 등에 관한 법률','009998','법률 제13525호(2015.12.1 개명)','개명법에 의제조항 없음'),
 '특수임무수행자 지원 및 단체설립에 관한 법률': ('renamed_no_deeming','certain','outdated','특수임무유공자 예우 및 단체설립에 관한 법률','009631','법률 제11029호(2011.8.4 개명)','명칭변경 경과조치만 있고 인용 의제조항 없음'),
 '파리협정': (T,'excluded','none','','','','파리협정 — 조약'),
 '폐광지역 개발 지원에 관한 특별법': ('renamed_no_deeming','certain','outdated','석탄산업전환지역 개발 지원에 관한 특별법','000288','법률 제21254호(2025.12.30 공포, 2026.3.31 시행)','의제조항 없음; 부칙 제2조②가 개별소비세법 해당 규정 개정 — 행은 already_amended'),
 '폐광지역개발 지원에 관한 특별법': ('renamed_no_deeming','certain','outdated','석탄산업전환지역 개발 지원에 관한 특별법','000288','법률 제21254호(2025.12.30 공포, 2026.3.31 시행)','띄어쓰기 이형 표기; 부칙 제2조②로 이미 개정 — 행은 already_amended'),
 '하천구역편입토지 보상에 관한 특별조치법': ('repealed','certain','outdated','하천편입토지 보상 등에 관한 특별조치법','010948','법률 제9543호(2009.3.25 제정, 구법 폐지)','의제조항 없음; 유일한 인용 행은 신법 자신의 의도적 구법 인용'),
 '항공법': ('renamed_deemed','probable','outdated','항공안전법 / 항공사업법 / 공항시설법','012524','법률 제14116호ㆍ제14115호ㆍ제14113호(2016.3.29 분법ㆍ폐지)','세 법 부칙(제55조ㆍ제26조ㆍ제18조) 모두 의제; 정의 조항이 셋으로 나뉨'),
 '해사안전법': ('renamed_deemed','probable','outdated','해사안전기본법 / 해상교통안전법','014483','법률 제19572호ㆍ제19573호(2023.7.25 분법, 2024.1.26 시행)','해상교통안전법 부칙 제11조ㆍ해사안전기본법 부칙 제7조 의제; 2행은 부칙 ⑭로 이미 개정(시행일 역전)'),
 '해양법에 관한 국제연합 협약': (T,'excluded','none','','','','유엔해양법협약 — 조약'),
 '해양법에 관한 국제연합협약': (T,'excluded','none','','','','유엔해양법협약(붙여쓴 표기) — 조약'),
 '화재예방, 소방시설 설치ㆍ유지 및 안전관리에 관한 법률': ('renamed_deemed','probable','outdated','소방시설 설치 및 관리에 관한 법률 / 화재의 예방 및 안전관리에 관한 법률','009503','법률 제18522호ㆍ제18523호(2021.11.30 분법)','소방시설법 부칙 제15조ㆍ화재예방법 부칙 제15조 의제'),
 '환경기술개발 및 지원에 관한 법률': ('renamed_deemed','probable','outdated','환경기술 및 환경산업 지원법','001774','법률 제10615호(2011.4.28 개명)','부칙 제9조 의제'),
 '환경분쟁 조정법': ('renamed_deemed','probable','outdated','환경분쟁 조정 및 환경피해 구제 등에 관한 법률','000170','법률 제20385호(2024.3.19 개명)','부칙 제13조 의제'),
 '환자기본법': ('not_yet_in_force','excluded','none','(공포, 시행 전)','015115','','2027.4.29 시행 예정인 신법'),
}

def short(line):
    i = line.find('다른 법')
    s = line[i:] if i >= 0 else line
    j = s.find('인용한 것으로 본다')
    return s[:j + len('인용한 것으로 본다')] if 0 <= j < 220 else s[:160]

rowc = {}
for i, r in enumerate(rows, 1):
    n = C.clean(r['target_name']); v = R[f"N{i:05d}"]
    rowc.setdefault(n, Counter())[f"{v['cls']}/{v['grade']}"] += 1

NAMES = {}
for n, c in sorted(rowc.items()):
    key = n if n in M else ('SOFA' if '합중국 군대의' in n or '합중국군대의' in n else None)
    assert key, n
    cls, grade, fam, succ, sid, ract, ev = M[key]
    d = DL.get(n)
    dq, dsrc = '', ''
    if d and d[2] and cls == 'renamed_deemed':
        dq = short(d[2]); dsrc = f"{d[0]} 부칙 {d[1]}"
    NAMES[n] = dict(**{"class": cls, "grade": grade, "family": fam, "successor": succ, "successor_id": sid,
                       "renaming_act": ract, "deeming_clause": dq, "deeming_source": dsrc,
                       "evidence": ev, "rows": sum(c.values()), "row_verdicts": dict(c)})

METHOD = ("Every one of the 224 rows was read individually (citing article full text from data/api/<citing_id>.json, "
          "the successor/old act text, its 부칙 incl. '다른 법률의 개정' and deeming clauses, and later versions of the citing act "
          "fetched from law.go.kr eflaw history). Row grade/class/note are manual verdicts; scripts/classify_names.py only gathers "
          "context and validates quotes. Classes: renamed_deemed(probable; certain when the cited provision has no counterpart so "
          "the deeming clause cannot reach it), renamed_no_deeming(certain), repealed(certain), typo_or_variant(wording), "
          "not_an_act(excluded: treaties, parser artefact), not_yet_in_force(excluded), already_amended(excluded: the renaming act's "
          "부칙 or a later version already fixed the citation but law.go.kr's 현행 text — the version with the latest 시행일 — was "
          "promulgated earlier and does not show it), intentional_old_version(excluded: deliberate reference to the old act/version). "
          "Quotes: citing_quote is a verbatim substring of one field, or of adjacent fields joined by a single space; "
          "target_quote is a verbatim substring of the target_source file (data/api/<ID>.json or data/api/names/<ID|old_MST>.json).")
