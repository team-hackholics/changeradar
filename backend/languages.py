"""Shows a student the texts of the app in Hindi or Marathi.

No AI is used here. All our sentences come from tasks.py, rules.py, questions.py and reports.py, so each one has a fixed
translation below. That way a number, a date or a "not" can never get lost, and nothing about a student goes to an AI.

The saved notice stays in English. We translate the answer of the backend on its way to the page (see translate_answer).
A line from the notice itself is never translated. A text that we do not know stays in English, never half of it.
"""

import re
from functools import lru_cache

LANGUAGES = ("hi", "mr")  # Hindi and Marathi

# What each part of an answer holds. Other parts, such as `quote`, are never touched.
PARTS = {
    "title": "sentence",
    "detail": "sentence",  # Also the message of an error.
    "reason": "sentence",
    "text": "sentence",
    "time_left": "time_left",
    "yours": "yours",
    "name": "event",
    "old": "rule_text",
    "new": "rule_text",
    "value": "rule_text",
}

# The English text, then Hindi, then Marathi. The words in {} are described in _hole.
TEXTS = {
    "sentence": [
        # The titles of tasks
        ("Upload your {list}", "ये दस्तावेज़ अपलोड करें: {list}", "ही कागदपत्रे अपलोड करा: {list}"),
        ("Apply for the {drive}", "{drive} के लिए आवेदन करें", "{drive}साठी अर्ज करा"),
        ("Report at {date}", "पहुँचने का समय: {date}", "पोहोचण्याची वेळ: {date}"),
        ("You are eligible again", "आप फिर से योग्य हैं", "तुम्ही पुन्हा पात्र आहात"),
        ("You are eligible for the {drive} again", "आप {drive} के लिए फिर से योग्य हैं", "तुम्ही {drive}साठी पुन्हा पात्र आहात"),
        ("You are no longer eligible", "अब आप योग्य नहीं हैं", "आता तुम्ही पात्र नाही"),
        ("You are no longer eligible for the {drive}", "अब आप {drive} के लिए योग्य नहीं हैं", "आता तुम्ही {drive}साठी पात्र नाही"),
        ("You no longer have this exam", "अब आपकी यह परीक्षा नहीं है", "आता तुमची ही परीक्षा नाही"),
        ("You no longer have the {any} exam", "अब आपकी {any} परीक्षा नहीं है", "आता तुमची {any} परीक्षा नाही"),
        ("You now have this exam", "अब आपकी यह परीक्षा है", "आता तुमची ही परीक्षा आहे"),
        ("You now have the {any} exam", "अब आपकी {any} परीक्षा है", "आता तुमची {any} परीक्षा आहे"),
        ("Your exam is now about {any}", "अब आपकी परीक्षा का विषय: {any}", "आता तुमच्या परीक्षेचा विषय: {any}"),
        ("Your exam is now on {date}", "आपकी परीक्षा का नया समय: {date}", "तुमच्या परीक्षेची नवीन वेळ: {date}"),
        ("Your exam is on {date}", "आपकी परीक्षा का समय: {date}", "तुमच्या परीक्षेची वेळ: {date}"),
        ("Your exam is now in {any}", "आपकी परीक्षा की नई जगह: {any}", "तुमच्या परीक्षेची नवीन जागा: {any}"),
        ("Your exam is in {any}", "आपकी परीक्षा की जगह: {any}", "तुमच्या परीक्षेची जागा: {any}"),
        # The text of tasks
        ("{any} students can now apply.", "{any} के छात्र अब आवेदन कर सकते हैं।", "{any} चे विद्यार्थी आता अर्ज करू शकतात."),
        (
            "The rule “{quote}” does not stop you any more, so you can apply.",
            "नियम “{quote}” अब आपको नहीं रोकता, इसलिए आप आवेदन कर सकते हैं।",
            "“{quote}” हा नियम आता तुम्हाला अडवत नाही, म्हणून तुम्ही अर्ज करू शकता.",
        ),
        (
            "There is no {rule} any more, so you can apply.",
            "यह शर्त अब नहीं है: {rule}। इसलिए आप आवेदन कर सकते हैं।",
            "ही अट आता नाही: {rule}. म्हणून तुम्ही अर्ज करू शकता.",
        ),
        (
            "The {rule} is now {value}, so you can apply.",
            "अब {rule} {value} है, इसलिए आप आवेदन कर सकते हैं।",
            "आता {rule} {value} आहे, म्हणून तुम्ही अर्ज करू शकता.",
        ),
        (
            "The {rule} has changed again, so your application counts.",
            "यह फिर से बदल गया है: {rule}। इसलिए आपका आवेदन मान्य है।",
            "हे पुन्हा बदलले आहे: {rule}. म्हणून तुमचा अर्ज ग्राह्य आहे.",
        ),
        ("Report at {date}.", "पहुँचने का समय: {date}।", "पोहोचण्याची वेळ: {date}."),
        (
            "You have already applied, but the {drive} now needs one more document.",
            "आपने पहले ही आवेदन कर दिया है, लेकिन {drive} के लिए अब एक और दस्तावेज़ चाहिए।",
            "तुम्ही आधीच अर्ज केला आहे, पण {drive}साठी आता आणखी एक कागदपत्र लागेल.",
        ),
        (
            "You have already applied, but the {drive} now needs {number} more documents.",
            "आपने पहले ही आवेदन कर दिया है, लेकिन {drive} के लिए अब {number} और दस्तावेज़ चाहिए।",
            "तुम्ही आधीच अर्ज केला आहे, पण {drive}साठी आता आणखी {number} कागदपत्रे लागतील.",
        ),
        (
            "You have already applied, but we still need your {list}.",
            "आपने पहले ही आवेदन कर दिया है, लेकिन ये दस्तावेज़ अभी बाकी हैं: {list}।",
            "तुम्ही आधीच अर्ज केला आहे, पण ही कागदपत्रे अजून बाकी आहेत: {list}.",
        ),
        ("The deadline is {shift}.", "अंतिम तारीख अब {shift} है।", "शेवटची तारीख आता {shift} आहे."),
        ("The deadline is also {shift}.", "अंतिम तारीख भी अब {shift} है।", "शेवटची तारीखही आता {shift} आहे."),
        (
            "You can still apply, but the notice has changed.",
            "आप अब भी आवेदन कर सकते हैं, लेकिन नोटिस बदल गया है।",
            "तुम्ही अजूनही अर्ज करू शकता, पण नोटीस बदलली आहे.",
        ),
        ("The {list} is now needed.", "अब यह भी चाहिए: {list}।", "आता हेही लागेल: {list}."),
        ("The {list} are now needed.", "अब ये भी चाहिए: {list}।", "आता हेही लागेल: {list}."),
        ("Submit your {list}.", "ये दस्तावेज़ जमा करें: {list}।", "ही कागदपत्रे जमा करा: {list}."),
        (
            "The notice did not give a clear {fact}, so {who} confirmed this one.",
            "नोटिस में {fact} साफ़ नहीं था, इसलिए {who} इसकी पुष्टि की है।",
            "नोटीसमध्ये हे स्पष्ट नव्हते: {fact}. म्हणून {who} याची खात्री केली आहे.",
        ),
        ("The {fact} was {value} before.", "पहले {fact}: {value}।", "आधी {fact}: {value}."),
        ("The revised notice gives this {fact}.", "यह जानकारी बदले हुए नोटिस से है: {fact}।", "ही माहिती बदललेल्या नोटीसमधून आहे: {fact}."),
        ("Fill the exam form", "परीक्षा फ़ॉर्म भरें", "परीक्षा अर्ज भरा"),
        ("Pay the exam fee", "परीक्षा शुल्क भरें", "परीक्षा शुल्क भरा"),
        ("Fill it on the college’s own site, not here.", "इसे कॉलेज की अपनी वेबसाइट पर भरें, यहाँ नहीं।", "हा कॉलेजच्या स्वतःच्या वेबसाइटवर भरा, इथे नाही."),
        ("Pay it on the college’s own site, not here.", "इसे कॉलेज की अपनी वेबसाइट पर भरें, यहाँ नहीं।", "हे कॉलेजच्या स्वतःच्या वेबसाइटवर भरा, इथे नाही."),
        ("The fee is {any}.", "शुल्क {any} है।", "शुल्क {any} आहे."),
        ("Only the office can mark the fee as paid.", "शुल्क भरा गया है, यह केवल कॉलेज ऑफिस दर्ज कर सकता है।", "शुल्क भरल्याची नोंद फक्त कॉलेज ऑफिस करू शकते."),
        ("This is about your {any} exam.", "यह आपकी {any} परीक्षा के बारे में है।", "हे तुमच्या {any} परीक्षेबद्दल आहे."),
        (
            "The exam is now about {any}, and you do not take it.",
            "परीक्षा का विषय अब {any} है, और यह आपका विषय नहीं है।",
            "परीक्षेचा विषय आता {any} आहे, आणि हा तुमचा विषय नाही.",
        ),
        ("{any} is not included in the revised notice.", "बदले हुए नोटिस में {any} शामिल नहीं है।", "बदललेल्या नोटीसमध्ये {any} समाविष्ट नाही."),
        ("The exam is now about {any}.", "परीक्षा का विषय अब {any} है।", "परीक्षेचा विषय आता {any} आहे."),
        ("{any} students now have this exam.", "{any} के छात्रों की अब यह परीक्षा है।", "{any} च्या विद्यार्थ्यांची आता ही परीक्षा आहे."),
        ("The notice “{quote}” says “{quote2}”.", "नोटिस “{quote}” में लिखा है: “{quote2}”।", "“{quote}” या नोटीसमध्ये लिहिले आहे: “{quote2}”."),
        ("{who} confirmed that you do not meet this.", "{who} पुष्टि की है कि आप यह शर्त पूरी नहीं करते।", "{who} खात्री केली आहे की तुम्ही ही अट पूर्ण करत नाही."),
        ("By the college’s records, you do not meet this.", "कॉलेज के रिकॉर्ड के अनुसार आप यह शर्त पूरी नहीं करते।", "कॉलेजच्या नोंदीनुसार तुम्ही ही अट पूर्ण करत नाही."),
        (
            "The family income limit is now {money}, and yours is above it.",
            "परिवार की आय की सीमा अब {money} है, और आपके परिवार की आय इससे ज़्यादा है।",
            "कौटुंबिक उत्पन्नाची मर्यादा आता {money} आहे, आणि तुमचे उत्पन्न त्यापेक्षा जास्त आहे.",
        ),
        (
            "The minimum CGPA is now {number}, and yours is {number2}.",
            "न्यूनतम CGPA अब {number} है, और आपका CGPA {number2} है।",
            "किमान CGPA आता {number} आहे, आणि तुमचा CGPA {number2} आहे.",
        ),
        (
            "{who} confirmed that this also applies to students who have already applied.",
            "{who} पुष्टि की है कि यह उन छात्रों पर भी लागू है जो पहले ही आवेदन कर चुके हैं।",
            "{who} खात्री केली आहे की ज्यांनी आधीच अर्ज केला आहे त्यांनाही हे लागू आहे.",
        ),
        # The reasons
        ("Takes {any}, and {clauses}.", "आपका विषय {any} है, और {clauses}।", "तुमचा विषय {any} आहे, आणि {clauses}."),
        ("Has this exam, and {clauses}.", "आपकी यह परीक्षा है, और {clauses}।", "तुमची ही परीक्षा आहे, आणि {clauses}."),
        (
            "{who} said that these notices are about two different exams, so nothing changes for this student.",
            "{who} बताया है कि ये नोटिस दो अलग परीक्षाओं के हैं, इसलिए आपके लिए कुछ नहीं बदला।",
            "{who} सांगितले आहे की या नोटिसा दोन वेगळ्या परीक्षांच्या आहेत, म्हणून तुमच्यासाठी काहीही बदललेले नाही.",
        ),
        (
            "{whom} must first say if both notices are about the same exam.",
            "{whom} पहले बताना होगा कि दोनों नोटिस एक ही परीक्षा के हैं या नहीं।",
            "दोन्ही नोटिसा एकाच परीक्षेच्या आहेत का, हे {whom} आधी सांगणे गरजेचे आहे.",
        ),
        ("The subject of this exam is not clear yet.", "इस परीक्षा का विषय अभी साफ़ नहीं है।", "या परीक्षेचा विषय अजून स्पष्ट नाही."),
        ("The new {rule} is not clear yet.", "नए नोटिस में यह अभी साफ़ नहीं है: {rule}।", "नवीन नोटीसमध्ये हे अजून स्पष्ट नाही: {rule}."),
        ("The exam is now about {any}, which this student takes.", "परीक्षा का विषय अब {any} है, जो आपका विषय है।", "परीक्षेचा विषय आता {any} आहे, जो तुमचा विषय आहे."),
        ("Had this exam, but {clauses}.", "पहले आपकी यह परीक्षा थी, लेकिन {clauses}।", "आधी तुमची ही परीक्षा होती, पण {clauses}."),
        (
            "Did not have this exam before, and does not have it now.",
            "यह परीक्षा पहले भी आपकी नहीं थी, और अब भी नहीं है।",
            "ही परीक्षा आधीही तुमची नव्हती, आणि आताही नाही.",
        ),
        (
            "{clauses}, and the office already decided this in an earlier version.",
            "{clauses}। कॉलेज ऑफिस ने यह फ़ैसला पिछले नोटिस में ही कर दिया था।",
            "{clauses}. कॉलेज ऑफिसने हा निर्णय आधीच्या नोटीसमध्येच घेतला होता.",
        ),
        (
            "{clauses}, and {who} said this also applies to students who have already applied.",
            "{clauses}। {who} बताया है कि यह उन छात्रों पर भी लागू है जो पहले ही आवेदन कर चुके हैं।",
            "{clauses}. {who} सांगितले आहे की ज्यांनी आधीच अर्ज केला आहे त्यांनाही हे लागू आहे.",
        ),
        ("Could apply before, but {clauses}.", "पहले आप आवेदन कर सकते थे, लेकिन {clauses}।", "आधी तुम्ही अर्ज करू शकत होता, पण {clauses}."),
        ("Already applied, but {clauses}.", "आपने पहले ही आवेदन कर दिया है, लेकिन {clauses}।", "तुम्ही आधीच अर्ज केला आहे, पण {clauses}."),
        ("Can still apply, but {clauses}.", "आप अब भी आवेदन कर सकते हैं, लेकिन {clauses}।", "तुम्ही अजूनही अर्ज करू शकता, पण {clauses}."),
        (
            "{who} said the new rule does not apply to students who have already applied.",
            "{who} बताया है कि नया नियम उन छात्रों पर लागू नहीं है जो पहले ही आवेदन कर चुके हैं।",
            "{who} सांगितले आहे की ज्यांनी आधीच अर्ज केला आहे त्यांना नवीन नियम लागू नाही.",
        ),
        (
            "Already applied, and nothing changes for this student.",
            "आपने पहले ही आवेदन कर दिया है, और आपके लिए कुछ नहीं बदला।",
            "तुम्ही आधीच अर्ज केला आहे, आणि तुमच्यासाठी काहीही बदललेले नाही.",
        ),
        (
            "Can still apply, and nothing changes for this student.",
            "आप अब भी आवेदन कर सकते हैं, और आपके लिए कुछ नहीं बदला।",
            "तुम्ही अजूनही अर्ज करू शकता, आणि तुमच्यासाठी काहीही बदललेले नाही.",
        ),
        (
            "The question about the {rule} in the earlier version is still open.",
            "पिछले नोटिस का यह सवाल अभी बाकी है: {rule}।",
            "आधीच्या नोटीसमधील हा प्रश्न अजून बाकी आहे: {rule}.",
        ),
        (
            "{whom} must first answer the question about “{quote}”.",
            "{whom} पहले इस सवाल का जवाब देना होगा: “{quote}”।",
            "{whom} आधी या प्रश्नाचे उत्तर देणे गरजेचे आहे: “{quote}”.",
        ),
        (
            "We have no record that shows if this student meets “{quote}”.",
            "हमारे पास ऐसा रिकॉर्ड नहीं है जिससे पता चले कि आप यह शर्त पूरी करते हैं या नहीं: “{quote}”।",
            "तुम्ही ही अट पूर्ण करता का, हे सांगणारी नोंद आमच्याकडे नाही: “{quote}”.",
        ),
        (
            "Already applied with CGPA {number}, which is below the new minimum of {number2}.",
            "आपने CGPA {number} के साथ पहले ही आवेदन कर दिया है, जो नए न्यूनतम {number2} से कम है।",
            "तुम्ही CGPA {number} सह आधीच अर्ज केला आहे, जो नवीन किमान {number2} पेक्षा कमी आहे.",
        ),
        ("The task for this is finished now.", "इसका काम अब पूरा हो गया है।", "याचे काम आता पूर्ण झाले आहे."),
        # Questions about a notice that a student uploaded
        ("The first notice said “{quote}”.", "पहले नोटिस में लिखा था: “{quote}”।", "पहिल्या नोटीसमध्ये लिहिले होते: “{quote}”."),
        ("The first notice said {value}.", "पहले नोटिस में था: {value}।", "पहिल्या नोटीसमध्ये होते: {value}."),
        ("The first notice did not mention the {rule}.", "पहले नोटिस में यह नहीं था: {rule}।", "पहिल्या नोटीसमध्ये हे नव्हते: {rule}."),
        ("The new one says “{quote}”.", "नए नोटिस में लिखा है: “{quote}”।", "नवीन नोटीसमध्ये लिहिले आहे: “{quote}”."),
        ("We could not find a clear line about the {rule} in the new one.", "नए नोटिस में इसके बारे में साफ़ लाइन नहीं मिली: {rule}।", "नवीन नोटीसमध्ये याबद्दल स्पष्ट ओळ सापडली नाही: {rule}."),
        ("The new one does not mention it.", "नए नोटिस में यह नहीं है।", "नवीन नोटीसमध्ये हे नाही."),
        ("The new one does not mention the {rule}.", "नए नोटिस में यह नहीं है: {rule}।", "नवीन नोटीसमध्ये हे नाही: {rule}."),
        ("What is the new deadline?", "नई अंतिम तारीख क्या है?", "नवीन शेवटची तारीख काय आहे?"),
        ("Which documents must students submit?", "छात्रों को कौन से दस्तावेज़ जमा करने हैं?", "विद्यार्थ्यांनी कोणती कागदपत्रे जमा करायची आहेत?"),
        ("Which branches can apply?", "कौन सी ब्रांच आवेदन कर सकती हैं?", "कोणत्या शाखा अर्ज करू शकतात?"),
        ("Which branches have this exam?", "यह परीक्षा किन ब्रांच की है?", "ही परीक्षा कोणत्या शाखांची आहे?"),
        ("What is the new minimum CGPA?", "नया न्यूनतम CGPA क्या है?", "नवीन किमान CGPA किती आहे?"),
        ("What time should students report?", "छात्रों को कितने बजे पहुँचना है?", "विद्यार्थ्यांनी किती वाजता पोहोचायचे आहे?"),
        ("What is the new limit, in rupees a year?", "नई सीमा क्या है, साल के कितने रुपये?", "नवीन मर्यादा किती आहे, वर्षाला किती रुपये?"),
        ("Which subject is the exam about?", "परीक्षा किस विषय की है?", "परीक्षा कोणत्या विषयाची आहे?"),
        ("When does the exam start?", "परीक्षा कब शुरू होगी?", "परीक्षा कधी सुरू होईल?"),
        ("What is the exam fee, in rupees?", "परीक्षा शुल्क कितने रुपये है?", "परीक्षा शुल्क किती रुपये आहे?"),
        ("What is the last date and time for the exam form?", "परीक्षा फ़ॉर्म की अंतिम तारीख और समय क्या है?", "परीक्षा अर्जाची शेवटची तारीख आणि वेळ काय आहे?"),
        ("Where is the exam?", "परीक्षा कहाँ है?", "परीक्षा कुठे आहे?"),
        (
            "Does the new {rule} apply to students who have already applied?",
            "क्या यह नया नियम उन छात्रों पर भी लागू है जो पहले ही आवेदन कर चुके हैं: {rule}?",
            "ज्यांनी आधीच अर्ज केला आहे त्यांनाही हा नवीन नियम लागू आहे का: {rule}?",
        ),
        ("The first notice is about {any}, and the new one is about {any2}.", "पहला नोटिस {any} के बारे में है, और नया {any2} के बारे में।", "पहिली नोटीस {any} बद्दल आहे, आणि नवीन {any2} बद्दल."),
        (
            "The first notice does not give a clear subject, and the new one is about {any}.",
            "पहले नोटिस में विषय साफ़ नहीं है, और नया नोटिस {any} के बारे में है।",
            "पहिल्या नोटीसमध्ये विषय स्पष्ट नाही, आणि नवीन नोटीस {any} बद्दल आहे.",
        ),
        ("Are both notices about the same exam?", "क्या दोनों नोटिस एक ही परीक्षा के बारे में हैं?", "दोन्ही नोटिसा एकाच परीक्षेबद्दल आहेत का?"),
        (
            "The AI found the rule “{quote}”, but we could not find this line in the notice.",
            "AI को यह नियम मिला: “{quote}”, लेकिन नोटिस में हमें यह लाइन नहीं मिली।",
            "AI ला हा नियम सापडला: “{quote}”, पण नोटीसमध्ये आम्हाला ही ओळ सापडली नाही.",
        ),
        ("Both notices say “{quote}”.", "दोनों नोटिस में लिखा है: “{quote}”।", "दोन्ही नोटिसांमध्ये लिहिले आहे: “{quote}”."),
        ("The new notice also says “{quote}”.", "नए नोटिस में यह भी लिखा है: “{quote}”।", "नवीन नोटीसमध्ये हेही लिहिले आहे: “{quote}”."),
        ("Do you meet this?", "क्या आप यह शर्त पूरी करते हैं?", "तुम्ही ही अट पूर्ण करता का?"),
        ("Does this rule still count?", "क्या यह नियम अब भी लागू है?", "हा नियम अजूनही लागू आहे का?"),
        (
            "Should we check this rule for every student: {rule_text}?",
            "क्या हम हर छात्र के लिए यह नियम जाँचें: {rule_text}?",
            "आम्ही प्रत्येक विद्यार्थ्यासाठी हा नियम तपासावा का: {rule_text}?",
        ),
        # Problems that a student can run into
        ("Please log in first.", "पहले लॉग इन करें।", "आधी लॉग इन करा."),
        ("We could not find that notice.", "यह नोटिस नहीं मिला।", "ही नोटीस सापडली नाही."),
        ("We could not find that task.", "यह काम नहीं मिला।", "हे काम सापडले नाही."),
        ("We could not find that student.", "यह छात्र नहीं मिला।", "हा विद्यार्थी सापडला नाही."),
        ("Please answer the question first.", "पहले सवाल का जवाब दें।", "आधी प्रश्नाचे उत्तर द्या."),
        ("Please answer yes or no.", "हाँ या नहीं में जवाब दें।", "हो किंवा नाही असे उत्तर द्या."),
        ("This task does not count any more.", "यह काम अब मान्य नहीं है।", "हे काम आता ग्राह्य नाही."),
        ("A newer notice changed this task.", "नए नोटिस से यह काम बदल गया है।", "नवीन नोटीसमुळे हे काम बदलले आहे."),
        ("Please refresh the page to see your tasks now.", "अपने अभी के काम देखने के लिए पेज रीफ़्रेश करें।", "तुमची आताची कामे पाहण्यासाठी पेज रिफ्रेश करा."),
        ("Please refresh the page.", "पेज रीफ़्रेश करें।", "पेज रिफ्रेश करा."),
        ("Only a task that is still to do can be marked as done.", "केवल बाकी काम को ही पूरा किया जा सकता है।", "फक्त बाकी असलेले कामच पूर्ण करता येते."),
        ("This change is already approved, so its answer cannot be changed.", "यह बदलाव पहले ही पक्का हो चुका है, इसलिए इसका जवाब नहीं बदल सकते।", "हा बदल आधीच पक्का झाला आहे, म्हणून त्याचे उत्तर बदलता येणार नाही."),
        ("This notice has no final result for you.", "इस नोटिस में आपका आख़िरी नतीजा अभी नहीं है।", "या नोटीसमध्ये तुमचा अंतिम निकाल अजून नाही."),
        ("You already reported this.", "आप यह पहले ही बता चुके हैं।", "तुम्ही हे आधीच कळवले आहे."),
        ("Please wait for the office to answer.", "कॉलेज ऑफिस के जवाब का इंतज़ार करें।", "कॉलेज ऑफिसच्या उत्तराची वाट पहा."),
        ("Please write what is wrong.", "लिखें कि क्या ग़लत है।", "काय चूक आहे ते लिहा."),
        ("Please type a question.", "एक सवाल लिखें।", "एक प्रश्न लिहा."),
        ("Please use {number} letters or fewer.", "{number} या उससे कम अक्षर लिखें।", "{number} किंवा कमी अक्षरे लिहा."),
        ("Please give a time, for example 10:00.", "समय लिखें, जैसे 10:00।", "वेळ लिहा, उदाहरणार्थ 10:00."),
        ("Please give a date and a time, for example 2027-01-10T17:00.", "तारीख और समय दोनों दें।", "तारीख आणि वेळ दोन्ही द्या."),
        ("Please write where the exam is, for example Hall B.", "लिखें कि परीक्षा कहाँ है, जैसे Hall B।", "परीक्षा कुठे आहे ते लिहा, उदाहरणार्थ Hall B."),
        ("Please give the limit in rupees a year, for example 250000.", "साल की सीमा रुपयों में लिखें, जैसे 250000।", "वर्षाची मर्यादा रुपयांत लिहा, उदाहरणार्थ 250000."),
        ("Please give the exam fee in whole rupees, for example 1200.", "परीक्षा शुल्क पूरे रुपयों में लिखें, जैसे 1200।", "परीक्षा शुल्क पूर्ण रुपयांत लिहा, उदाहरणार्थ 1200."),
        ("Please give a CGPA from 0 to 10, for example 7.5.", "0 से 10 के बीच CGPA लिखें, जैसे 7.5।", "0 ते 10 मधील CGPA लिहा, उदाहरणार्थ 7.5."),
        ("Please write at least one item.", "कम से कम एक चीज़ लिखें।", "किमान एक गोष्ट लिहा."),
        ("Use commas between items.", "चीज़ों के बीच कॉमा लगाएँ।", "गोष्टींमध्ये स्वल्पविराम द्या."),
        ("We do not know the branch “{quote}”.", "हम यह ब्रांच नहीं जानते: “{quote}”।", "ही शाखा आम्हाला माहीत नाही: “{quote}”."),
        ("We do not know the subject “{quote}”.", "हम यह विषय नहीं जानते: “{quote}”।", "हा विषय आम्हाला माहीत नाही: “{quote}”."),
        ("Please use: {any}.", "इनमें से चुनें: {any}।", "यांतून निवडा: {any}."),
        ("Each file must be 10 MB or smaller.", "हर फ़ाइल 10 MB या उससे छोटी होनी चाहिए।", "प्रत्येक फाईल 10 MB किंवा त्यापेक्षा लहान असावी."),
        ("The AI could not read the notices just now.", "AI अभी नोटिस नहीं पढ़ सका।", "AI ला आत्ता नोटीस वाचता आली नाही."),
        ("Please try again in a minute.", "एक मिनट बाद फिर कोशिश करें।", "एका मिनिटाने पुन्हा प्रयत्न करा."),
        ("The old notice: {sentence}", "पुराना नोटिस: {sentence}", "जुनी नोटीस: {sentence}"),
        ("The new notice: {sentence}", "नया नोटिस: {sentence}", "नवीन नोटीस: {sentence}"),
        ("This file is not a PDF.", "यह फ़ाइल PDF नहीं है।", "ही फाईल PDF नाही."),
        ("This file could not be opened as a PDF.", "यह PDF फ़ाइल नहीं खुली।", "ही PDF फाईल उघडली नाही."),
        ("This PDF has no text.", "इस PDF में कोई टेक्स्ट नहीं है।", "या PDF मध्ये मजकूर नाही."),
        (
            "This file has a list of students, so we did not send it to the AI.",
            "इस फ़ाइल में छात्रों की सूची है, इसलिए हमने इसे AI को नहीं भेजा।",
            "या फाईलमध्ये विद्यार्थ्यांची यादी आहे, म्हणून आम्ही ती AI ला पाठवली नाही.",
        ),
        ("We could not read this scan safely.", "हम यह स्कैन ठीक से नहीं पढ़ सके।", "हे स्कॅन आम्हाला नीट वाचता आले नाही."),
        ("It may be too blurry, or not in English.", "शायद यह बहुत धुंधला है, या अंग्रेज़ी में नहीं है।", "कदाचित ते खूप अस्पष्ट आहे, किंवा इंग्रजीत नाही."),
        ("This scan could not be read.", "यह स्कैन नहीं पढ़ा जा सका।", "हे स्कॅन वाचता आले नाही."),
        ("Please scan it again.", "इसे फिर से स्कैन करें।", "ते पुन्हा स्कॅन करा."),
        ("This scan took too long to read.", "इस स्कैन को पढ़ने में बहुत समय लगा।", "हे स्कॅन वाचायला खूप वेळ लागला."),
        ("Please try a smaller or clearer one.", "छोटा या ज़्यादा साफ़ स्कैन आज़माएँ।", "लहान किंवा अधिक स्पष्ट स्कॅन वापरून पहा."),
        (
            "This PDF is a scan, and reading scans is not set up on this server.",
            "यह PDF एक स्कैन है, और इस सर्वर पर स्कैन पढ़ने की सुविधा नहीं है।",
            "ही PDF स्कॅन आहे, आणि या सर्व्हरवर स्कॅन वाचण्याची सोय नाही.",
        ),
        ("This scan is too long.", "यह स्कैन बहुत लंबा है।", "हे स्कॅन खूप मोठे आहे."),
        ("Please upload {number} pages or fewer.", "{number} या उससे कम पेज अपलोड करें।", "{number} किंवा कमी पाने अपलोड करा."),
        (
            "we could not tell if it is about a placement, a scholarship or an exam.",
            "यह पता नहीं चला कि यह प्लेसमेंट, स्कॉलरशिप या परीक्षा के बारे में है।",
            "हे प्लेसमेंट, स्कॉलरशिप की परीक्षेबद्दल आहे ते कळले नाही.",
        ),
        (
            "we found none of the details we look for, such as a deadline or a time.",
            "इसमें अंतिम तारीख या समय जैसी कोई जानकारी नहीं मिली।",
            "यात शेवटची तारीख किंवा वेळ अशी कोणतीही माहिती सापडली नाही.",
        ),
        ("we could not find its date.", "इसकी तारीख नहीं मिली।", "याची तारीख सापडली नाही."),
        ("Every notice needs a date on it.", "हर नोटिस पर तारीख होनी चाहिए।", "प्रत्येक नोटीसवर तारीख असावी."),
        ("The old notice is about: {any}.", "पुराना नोटिस इसके बारे में है: {any}।", "जुनी नोटीस याबद्दल आहे: {any}."),
        ("The new one is about: {any}.", "नया नोटिस इसके बारे में है: {any}।", "नवीन नोटीस याबद्दल आहे: {any}."),
        ("Please check the files.", "फ़ाइलें जाँच लें।", "फाईल्स तपासा."),
        ("The office has already published this notice.", "कॉलेज ऑफिस यह नोटिस पहले ही जारी कर चुका है।", "कॉलेज ऑफिसने ही नोटीस आधीच जाहीर केली आहे."),
        ("Your tasks from it are on the Student tasks page.", "इसके काम “मेरे काम” पेज पर हैं।", "त्याची कामे “माझी कामे” पेजवर आहेत."),
        # A reason that is only "Mechanical is not included in either version."
        ("{clauses}.", "{clauses}।", "{clauses}."),
    ],
    "clause": [
        ("nothing changes for this student", "आपके लिए कुछ नहीं बदला", "तुमच्यासाठी काहीही बदललेले नाही"),
        ("the new list of documents is not clear yet", "दस्तावेज़ों की नई सूची अभी साफ़ नहीं है", "कागदपत्रांची नवीन यादी अजून स्पष्ट नाही"),
        ("the new deadline is not clear yet", "नई अंतिम तारीख अभी साफ़ नहीं है", "नवीन शेवटची तारीख अजून स्पष्ट नाही"),
        ("the exam form is still to be filled", "परीक्षा फ़ॉर्म भरना अभी बाकी है", "परीक्षा अर्ज भरणे अजून बाकी आहे"),
        ("fewer documents are needed", "अब कम दस्तावेज़ चाहिए", "आता कमी कागदपत्रे लागतील"),
        ("there is now a deadline", "अब एक अंतिम तारीख है", "आता एक शेवटची तारीख आहे"),
        ("the deadline is {shift}", "अंतिम तारीख अब {shift} है", "शेवटची तारीख आता {shift} आहे"),
        ("the {facts_in} has changed", "{facts_in} बदलाव हुआ है", "{facts_in} बदल झाला आहे"),
        ("the {facts_in} have changed", "{facts_in} बदलाव हुआ है", "{facts_in} बदल झाला आहे"),
        ("the {facts} was confirmed by {who}", "{who} इसकी पुष्टि की है: {facts}", "{who} याची खात्री केली आहे: {facts}"),
        ("the {facts} were confirmed by {who}", "{who} इनकी पुष्टि की है: {facts}", "{who} यांची खात्री केली आहे: {facts}"),
        ("the {facts} is not clear yet", "यह अभी साफ़ नहीं है: {facts}", "हे अजून स्पष्ट नाही: {facts}"),
        ("the {facts} are not clear yet", "ये अभी साफ़ नहीं हैं: {facts}", "हे अजून स्पष्ट नाही: {facts}"),
        ("the {list} is missing", "{list} जमा करना बाकी है", "{list} जमा करणे बाकी आहे"),
        ("the {list} are missing", "{list} जमा करना बाकी है", "{list} जमा करणे बाकी आहे"),
        ("the {list} is now needed", "अब {list} भी चाहिए", "आता {list} हेही लागेल"),
        ("the {list} are now needed", "अब {list} भी चाहिए", "आता {list} हेही लागेल"),
        ("does not take {any}", "{any} आपका विषय नहीं है", "{any} हा तुमचा विषय नाही"),
        ("the rule “{quote}” is not met", "नियम “{quote}” पूरा नहीं होता", "“{quote}” हा नियम पूर्ण होत नाही"),
        ("the rule “{quote}” does not stop this student any more", "नियम “{quote}” अब आपको नहीं रोकता", "“{quote}” हा नियम आता तुम्हाला अडवत नाही"),
        ("CGPA {number} is below the minimum of {number2}", "CGPA {number} न्यूनतम {number2} से कम है", "CGPA {number} हा किमान {number2} पेक्षा कमी आहे"),
        ("CGPA {number} is below the new minimum of {number2}", "CGPA {number} नए न्यूनतम {number2} से कम है", "CGPA {number} हा नवीन किमान {number2} पेक्षा कमी आहे"),
        ("CGPA {number} meets the minimum of {number2}", "CGPA {number} न्यूनतम {number2} की शर्त पूरी करता है", "CGPA {number} किमान {number2} ची अट पूर्ण करतो"),
        ("CGPA {number} meets the new minimum of {number2}", "CGPA {number} नए न्यूनतम {number2} की शर्त पूरी करता है", "CGPA {number} नवीन किमान {number2} ची अट पूर्ण करतो"),
        ("family income is above the limit of {money}", "परिवार की आय {money} की सीमा से ज़्यादा है", "कौटुंबिक उत्पन्न {money} या मर्यादेपेक्षा जास्त आहे"),
        ("family income is above the new limit of {money}", "परिवार की आय {money} की नई सीमा से ज़्यादा है", "कौटुंबिक उत्पन्न {money} या नवीन मर्यादेपेक्षा जास्त आहे"),
        ("family income is within the new limit of {money}", "परिवार की आय {money} की नई सीमा के अंदर है", "कौटुंबिक उत्पन्न {money} या नवीन मर्यादेत आहे"),
        ("there is no income limit now", "अब आय की कोई सीमा नहीं है", "आता उत्पन्नाची मर्यादा नाही"),
        ("{any} is now included", "{any} अब शामिल है", "{any} आता समाविष्ट आहे"),
        ("{any} is no longer included", "{any} अब शामिल नहीं है", "{any} आता समाविष्ट नाही"),
        ("{any} is not included in either version", "{any} दोनों नोटिस में शामिल नहीं है", "{any} दोन्ही नोटिसांमध्ये समाविष्ट नाही"),
    ],
    "shift": [
        ("{number} day earlier", "पहले से {number} दिन जल्दी", "आधीपेक्षा {number} दिवस लवकर"),
        ("{number} days earlier", "पहले से {number} दिन जल्दी", "आधीपेक्षा {number} दिवस लवकर"),
        ("{number} day later", "पहले से {number} दिन बाद", "आधीपेक्षा {number} दिवस नंतर"),
        ("{number} days later", "पहले से {number} दिन बाद", "आधीपेक्षा {number} दिवस नंतर"),
        ("earlier on the same day", "उसी दिन, लेकिन पहले से जल्दी", "त्याच दिवशी, पण आधीपेक्षा लवकर"),
        ("later on the same day", "उसी दिन, लेकिन पहले से देर में", "त्याच दिवशी, पण आधीपेक्षा उशिरा"),
    ],
    "time_left": [
        ("due in {amount}", "{amount} बाकी", "{amount} बाकी"),
        ("{amount} late", "{amount} की देरी", "{amount} उशीर"),
    ],
    "amount": [
        ("{number} days", "{number} दिन", "{number} दिवस"),
        ("{number} hour", "{number} घंटा", "{number} तास"),
        ("{number} hours", "{number} घंटे", "{number} तास"),
        ("less than an hour", "एक घंटे से कम", "एका तासापेक्षा कमी"),
    ],
    "yours": [
        ("Not applied yet", "अभी आवेदन नहीं किया", "अजून अर्ज केलेला नाही"),
        ("Nothing sent yet", "अभी कुछ नहीं भेजा", "अजून काहीही पाठवलेले नाही"),
        ("Sent {list}", "भेजा: {list}", "पाठवले: {list}"),
        ("Meets the rule", "नियम पूरा होता है", "नियम पूर्ण होतो"),
        ("Does not meet the rule", "नियम पूरा नहीं होता", "नियम पूर्ण होत नाही"),
        ("Within the limit", "सीमा के अंदर", "मर्यादेत"),
        ("Above the limit", "सीमा से ज़्यादा", "मर्यादेपेक्षा जास्त"),
    ],
    "event": [("{any} exam", "{any} परीक्षा", "{any} परीक्षा"), ("Exam", "परीक्षा", "परीक्षा")],
    "rule_text": [
        ("No active backlogs", "कोई बैकलॉग बाकी नहीं", "एकही बॅकलॉग बाकी नको"),
        ("At most {number} active backlogs", "ज़्यादा से ज़्यादा {number} बैकलॉग", "जास्तीत जास्त {number} बॅकलॉग"),
        ("Only year {number}", "केवल साल {number}", "फक्त वर्ष {number}"),
        ("At least {number}% in class {number2}", "कक्षा {number2} में कम से कम {number}%", "इयत्ता {number2} मध्ये किमान {number}%"),
        ("The office checks this", "यह कॉलेज ऑफिस जाँचता है", "हे कॉलेज ऑफिस तपासते"),
        ("Not a rule", "यह नियम नहीं है", "हा नियम नाही"),
    ],
    "drive": [
        ("placement drive", "प्लेसमेंट ड्राइव", "प्लेसमेंट ड्राइव्ह"),
        ("scholarship", "स्कॉलरशिप", "स्कॉलरशिप"),
    ],
    # Who did something, and who has to do something.
    "who": [("the office", "कॉलेज ऑफिस ने", "कॉलेज ऑफिसने"), ("you", "आपने", "तुम्ही")],
    "whom": [("the office", "कॉलेज ऑफिस को", "कॉलेज ऑफिसने"), ("you", "आपको", "तुम्ही")],
    "fact": [
        ("subject", "विषय", "विषय"),
        ("exam time", "परीक्षा का समय", "परीक्षेची वेळ"),
        ("reporting time", "पहुँचने का समय", "पोहोचण्याची वेळ"),
        ("hall", "हॉल", "हॉल"),
        ("form deadline", "फ़ॉर्म की अंतिम तारीख", "अर्जाची शेवटची तारीख"),
        ("exam fee", "परीक्षा शुल्क", "परीक्षा शुल्क"),
        ("time", "समय", "वेळ"),
    ],
    "fact_in": [
        ("subject", "विषय में", "विषयात"),
        ("exam time", "परीक्षा के समय में", "परीक्षेच्या वेळेत"),
        ("reporting time", "पहुँचने के समय में", "पोहोचण्याच्या वेळेत"),
        ("hall", "हॉल में", "हॉलमध्ये"),
        ("form deadline", "फ़ॉर्म की अंतिम तारीख में", "अर्जाच्या शेवटच्या तारखेत"),
        ("exam fee", "परीक्षा शुल्क में", "परीक्षा शुल्कात"),
    ],
    "rule": [
        ("minimum CGPA", "न्यूनतम CGPA", "किमान CGPA"),
        ("CGPA rule", "CGPA का नियम", "CGPA चा नियम"),
        ("family income limit", "परिवार की आय की सीमा", "कौटुंबिक उत्पन्नाची मर्यादा"),
        ("income limit", "आय की सीमा", "उत्पन्नाची मर्यादा"),
        ("list of branches", "ब्रांचों की सूची", "शाखांची यादी"),
        ("backlog rule", "बैकलॉग का नियम", "बॅकलॉगचा नियम"),
        ("year rule", "साल का नियम", "वर्षाचा नियम"),
        ("class 10 rule", "कक्षा 10 का नियम", "इयत्ता 10 चा नियम"),
        ("class 12 rule", "कक्षा 12 का नियम", "इयत्ता 12 चा नियम"),
        ("rule “{quote}”", "नियम “{quote}”", "नियम “{quote}”"),
        ("deadline", "अंतिम तारीख", "शेवटची तारीख"),
        ("documents", "दस्तावेज़", "कागदपत्रे"),
        ("branches", "ब्रांच", "शाखा"),
        ("reporting time", "पहुँचने का समय", "पोहोचण्याची वेळ"),
        ("subject", "विषय", "विषय"),
        ("exam time", "परीक्षा का समय", "परीक्षेची वेळ"),
        ("hall", "हॉल", "हॉल"),
        ("exam fee", "परीक्षा शुल्क", "परीक्षा शुल्क"),
    ],
}

AND = {"hi": " और ", "mr": " आणि "}
MONTHS = {
    "January": ("जनवरी", "जानेवारी"),
    "February": ("फ़रवरी", "फेब्रुवारी"),
    "March": ("मार्च", "मार्च"),
    "April": ("अप्रैल", "एप्रिल"),
    "May": ("मई", "मे"),
    "June": ("जून", "जून"),
    "July": ("जुलाई", "जुलै"),
    "August": ("अगस्त", "ऑगस्ट"),
    "September": ("सितंबर", "सप्टेंबर"),
    "October": ("अक्टूबर", "ऑक्टोबर"),
    "November": ("नवंबर", "नोव्हेंबर"),
    "December": ("दिसंबर", "डिसेंबर"),
}
DATE = re.compile(r"(?:(\d{1,2}) ([A-Z][a-z]+), )?(\d{1,2}:\d\d [AP]M)")
MONEY = re.compile(r"(₹[\d,]+) a year")


def translate_answer(data, language: str):
    """The same answer, with our own texts in this language."""
    if isinstance(data, list):
        return [translate_answer(item, language) for item in data]
    if not isinstance(data, dict):
        return data
    result = {}
    for key, value in data.items():
        if isinstance(value, str) and key in PARTS:
            # A question can have two texts: one worded by the AI, and our own, which we can translate.
            own = data.get("fixed_text") if key == "text" else None
            result[key] = translate(own or value, language, PARTS[key], value)
        else:
            result[key] = translate_answer(value, language)
    if data.get("fixed_text") and result.get("text") != data.get("text"):
        del result["fixed_text"]  # This is our own text now, so the page must not say "Worded by AI".
    return result


def translate(text: str, language: str, kind: str = "sentence", otherwise: str | None = None) -> str:
    """The text in this language, or `otherwise` (usually the English text) if we do not know it."""
    return _translate(text, language, kind) or (text if otherwise is None else otherwise)


@lru_cache(maxsize=4096)
def _translate(text: str, language: str, kind: str) -> str | None:
    # Longer texts first, or the end of one sentence could look like a part of the one before it.
    if kind == "sentence":
        for end in re.finditer(r"(?<=[.?”]) ", text):
            first, rest = _one(text[: end.start()], language, kind), text[end.end() :]
            if first and (rest := _translate(rest, language, kind)):
                return f"{first} {rest}"
    if kind == "clause":
        for middle in re.finditer(r", and |, | and ", text):
            first, rest = _one(text[: middle.start()], language, kind), text[middle.end() :]
            if first and (rest := _translate(rest, language, kind)):
                return first + (", " if middle.group() == ", " else AND[language]) + rest
    return _one(text, language, kind)


def _one(text: str, language: str, kind: str) -> str | None:
    for pattern, holes, *versions in _patterns(kind):
        found = pattern.fullmatch(text)
        if not found:
            continue
        words = {name: _hole(name.rstrip("2"), found[name], language) for name in holes}
        if None not in words.values():
            return versions[LANGUAGES.index(language)].format(**words)
    return None


@lru_cache
def _patterns(kind: str) -> list[tuple]:
    """"The deadline is {shift}." becomes a pattern that finds the text of {shift}."""
    result = []
    # The text with the most fixed words first, because "The exam is now about {any}." also fits longer sentences.
    for english, hindi, marathi in sorted(TEXTS[kind], key=lambda texts: -len(re.sub(r"\{\w+\}", "", texts[0]))):
        parts = re.split(r"\{(\w+)\}", english)
        pattern = "".join(re.escape(part) if at % 2 == 0 else f"(?P<{part}>.+?)" for at, part in enumerate(parts))
        result.append((re.compile(pattern), parts[1::2], hindi, marathi))
    return result


def _hole(name: str, text: str, language: str) -> str | None:
    """What stands in a {}. None if it does not fit, and then the sentence is another one."""
    if name in ("any", "quote"):
        # The words of the notice, or a name. A quote ends at its ”, so it can never swallow the next sentence.
        return None if "”" in text else text
    if name == "number":
        return text if re.fullmatch(r"\d+(\.\d+)?", text) else None
    if name == "date":
        return _date(text, language)
    if name == "money":
        return _money(text, language)
    if name == "value":
        return _date(text, language) or _money(text, language) or _list(text, language)
    if name == "list":
        return _list(text, language)
    if name in ("facts", "facts_in"):
        kind = name.replace("facts", "fact")
        words = [_one(word, language, kind) for word in re.split(r", | and ", text)]
        return None if None in words else _join(words, language)
    if name == "clauses":
        # At the start of a sentence, the first letter is a capital one.
        return _translate(text, language, "clause") or _translate(text[0].lower() + text[1:], language, "clause")
    if name in ("who", "whom"):
        return _one(text[0].lower() + text[1:], language, name)
    if name == "rule_text":
        return _one(text[0].upper() + text[1:], language, name)
    return _translate(text, language, name)


def _date(text: str, language: str) -> str | None:
    found = DATE.fullmatch(text)
    if not found:
        return None
    day, month, time = found.groups()
    if not day:
        return time
    return f"{day} {MONTHS[month][LANGUAGES.index(language)]}, {time}" if month in MONTHS else None


def _money(text: str, language: str) -> str | None:
    found = MONEY.fullmatch(text)
    return found and f"{'सालाना' if language == 'hi' else 'वार्षिक'} {found[1]}"


def _list(text: str, language: str) -> str:
    """The names of documents and branches stay as they are in the notice."""
    first, found, last = text.rpartition(" and ")
    return f"{first}{AND[language]}{last}" if found else text


def _join(words: list[str], language: str) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])}{AND[language]}{words[-1]}"
