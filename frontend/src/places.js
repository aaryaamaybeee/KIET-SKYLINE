// id, short label, full name, category, map x, map ground y, width, height, wall, roof, kind, description
const rows = [
  ["a", "Block A", "Block A · Admin Tower", "Administration", 450, 120, 90, 62, "#f6dfc0", "#b9553f", "tower", "Administrative offices, accounts and student service counters."],
  ["b", "Block B", "Block B · ECE", "Academic", 295, 165, 110, 62, "#f6d2c4", "#a94b3d", "", "Electronics and Communication Engineering."],
  ["c", "Block C", "Block C · CSE", "Academic", 345, 270, 135, 75, "#d3ead6", "#3f7a55", "", "Computer Science and Engineering."],
  ["d", "Block D", "Block D · ELCE, EEE", "Academic", 150, 255, 100, 58, "#f9e6a8", "#b98a1f", "", "Electrical and Electronics departments."],
  ["e", "Block E", "Block E · CS", "Academic", 215, 375, 100, 58, "#e6d6ee", "#80598f", "", "Computer Science department."],
  ["ksop", "Pharmacy", "KSOP · Pharmacy", "Academic", 800, 165, 100, 56, "#f6f1e2", "#4f8f7a", "", "KIET School of Pharmacy."],
  ["g", "Block G", "Block G · IT, CSIT, Data Security", "Academic", 650, 270, 115, 68, "#fbd9b6", "#b9642f", "", "IT, CSIT and Data Security."],
  ["h", "Block H", "Block H · AI, ML, DS", "Academic", 740, 375, 120, 70, "#f6cfd8", "#a63d57", "", "AI, Machine Learning and Data Science."],
  ["clubs", "Clubs", "Tech and Non-Tech Clubs", "Campus life", 580, 385, 80, 38, "#fdeccb", "#c4673f", "", "Student clubs and activity rooms."],
  ["mgmt", "Management", "Management Block", "Academic", 670, 125, 100, 52, "#e9e3c4", "#7d7038", "", "Management studies."],
  ["crpc", "CRPC", "Placement Cell · CRPC", "Placement", 362, 82, 78, 58, "#d6ecea", "#2f7a6a", "", "Training, placement drives and recruiter coordination."],
  ["ground", "Playground", "Playground", "Sports", 140, 505, 180, 90, "#8cc47a", "#d9825b", "field", "Sports ground and running track."],
  ["mpc", "MPC", "MPC", "Events", 450, 375, 130, 50, "#fbe3bd", "#b4503c", "columns", "Multi-purpose centre for events and seminars."],
  ["library", "Library", "Central Library", "Library", 545, 195, 120, 50, "#fdf3df", "#c98f4e", "columns", "Reading halls, book lending and digital resources."],
  ["hostels", "Hostels", "Hostels", "Residence", 765, 495, 150, 68, "#f3d0b8", "#9d4b35", "", "Student residences with warden offices."],
  ["gate", "Main Gate", "Main Gate", "Entry", 450, 530, 90, 40, "#f4d49a", "#9a4f33", "", "Main entrance and security desk."],
];
export const PLACES = rows.map(([id, label, name, type, x, y, w, h, wall, roof, kind, about]) => ({ id, label, name, type, x, y, w, h, wall, roof, kind, about }));
export const GATE = PLACES[PLACES.length - 1];
