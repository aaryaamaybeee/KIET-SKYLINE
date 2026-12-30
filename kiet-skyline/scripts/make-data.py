import json
B=[("Block A","Admin Tower","Offices, scholarships & more",["Admissions","Fee structure","IT administration office"],"admissions","admin,administration,block a,office,scholarship"),
("Block B","ECE","Electronics & Communication",["Courses & syllabus","Timetable & exams","Communication labs"],"academic","ece,electronics,communication,block b"),
("Block C","CSE","Computer Science & Engineering",["Courses & syllabus","Timetable & exams","Coding labs & projects"],"academic","cse,computer science,block c,coding"),
("Block D","ELCE, EEE","ELCE and Electrical Engineering",["Courses & syllabus","Timetable & exams","Electrical & electronics labs"],"academic","elce,eee,electrical,block d"),
("Block E","CS","Computer Science",["Courses & syllabus","Timetable & exams","CS labs"],"academic","cs department,block e"),
("KSOP","Pharmacy","Pharmacy Department",["Pharmacy courses","Timetable & exams","Lab info"],"academic","pharmacy,pharma,ksop,bpharm"),
("Block G","IT, CSIT, Data Security","IT, CSIT and Data Security",["Courses & syllabus","Timetable & exams","Security labs"],"academic","it department,csit,data security,security,block g"),
("Block H","AI, ML, DS","AI, ML and Data Science",["Courses & syllabus","Timetable & exams","AI & data labs"],"academic","ai,ml,machine learning,artificial intelligence,data science,ds,block h"),
("Clubs","Tech / Non-Tech","Events and auditorium",["Events","Recruitment","Clubs & gallery"],"campus","club,clubs,auditorium,fest,society"),
("Management","","Management studies",["Programs & courses","Timetable & exams","Faculty & contacts"],"academic","management,mba,bba"),
("Placement","CRPC","Placement & recruitment",["Placement charts","Recruiters","Branch stats"],"placement","placement,placements,crpc,training"),
("Playground","","Locations, sports, timings",["Locations","Sports","Timings"],"campus","playground,ground,sports,cricket,football"),
("MPC","","Doctor, shops, games",["Doctor schedule","Availability","Sports gear"],"campus","mpc,doctor,medical,shop,canteen"),
("Library","","Timings, rules, e-resources",["Library timings","Rules","E-resources"],"campus","library,books,reading"),
("Hostels","","Fees, timings and menu",["Hostel fees","In / out timings","Mess menu"],"campus","hostel,hostels,warden,mess,room"),
("Entry Gate","Student Portal","Student portal sign-in",["Login & attendance","Registered courses","Fees due"],"portal","gate,entry,portal,student portal,login")]
H=[330,280,360,300,270,250,340,310,230,260,400,120,200,290,320,170]
WK={"Admissions":"admission,admissions,apply,eligibility,counselling,process,dakhila,प्रवेश","Fee structure":"fee,fees,tuition,charges,kitna,फीस,paisa,cost","IT administration office":"it office,administration,certificate,bonafide",
"Courses & syllabus":"course,courses,syllabus,subjects,curriculum,branch,padhai,पाठ्यक्रम","Timetable & exams":"timetable,exam,exams,schedule,datesheet,pariksha,परीक्षा,calendar",
"Communication labs":"lab,labs,practical","Coding labs & projects":"lab,labs,project,projects,coding","Electrical & electronics labs":"lab,labs,practical","CS labs":"lab,labs","Pharmacy courses":"course,courses,pharmacy","Lab info":"lab,labs","Security labs":"lab,labs,security","AI & data labs":"lab,labs,gpu",
"Events":"event,events,fest,upcoming","Recruitment":"recruitment,join,membership,audition","Clubs & gallery":"gallery,photos,club,clubs","Programs & courses":"program,programs,mba,courses","Faculty & contacts":"faculty,professor,contact,phone,email",
"Placement charts":"placement chart,placements,package,lpa,salary,chart,placement","Recruiters":"recruiter,recruiters,company,companies,hiring","Branch stats":"branch stats,branch wise,average package,stats",
"Locations":"location,kahan,where,ground","Sports":"sports,cricket,football,basketball,khel,खेल","Timings":"playground timing,ground timing",
"Doctor schedule":"doctor,medical,health,clinic,dawai","Availability":"availability,shop,store,canteen,games","Sports gear":"gear,equipment,bat,ball",
"Library timings":"library timing,library timings,library open,library time","Rules":"library rules,fine,issue,borrow","E-resources":"e-resources,ebook,ebooks,journal,journals,nptel,digital library",
"Hostel fees":"hostel fee,hostel fees,room rent,hostel charges","In / out timings":"hostel timing,hostel timings,curfew,in out,gate timing","Mess menu":"mess,menu,food,khana,खाना",
"Login & attendance":"login,attendance,present,my attendance,हाजिरी","Registered courses":"registered courses,my courses,enrolled","Fees due":"fees due,due,pending,balance,my fees"}
buildings=[];docs=[]
for i,(n,s,sub,w,ag,bk) in enumerate(B):
    name=f"{n} · {s}" if s else n
    buildings.append({"no":i+1,"name":name,"short":n,"sub":s or "","about":sub,"h":H[i],"windows":w})
    docs.append({"id":f"b{i+1}-about","agent":ag,"building":i,"window":0,"title":name,"keywords":bk.split(",")+["where","kahan","location","कहाँ"] if False else bk.split(","),
      "text":f"{name} covers {sub.lower()}. Find it on the skyline as building {i+1}.","source":"buildings.json"})
    for k,t in enumerate(w):
        a=ag
        if n=="Block A" and t=="IT administration office": a="admissions"
        docs.append({"id":f"b{i+1}-w{k+1}","agent":a,"building":i,"window":k,"title":t,"keywords":WK[t].split(","),
          "text":f"{t} ({name}): Demo information. Official details are not loaded yet. Verify with the college office.","source":f"docs.json#{t}"})
json.dump(buildings,open("src/data/buildings.json","w"),ensure_ascii=False,indent=1)
json.dump(docs,open("src/data/docs.json","w"),ensure_ascii=False,indent=1)
