import Button from "@/components/Button";
import SkillTable from "../components/SkillTable";
import RecordCourseRowPlayerColumn from "../components/RecordCourseRowPlayerColumn";
import Podium from "../components/Podium";
import EventLog from "../components/EventLog";
import { getRanking, getCourses, getPlayers, getEvents } from "@/lib/api";
import RecordPlayerRowCourseColumn from "@/components/RecordPlayerRowCourseColumn";
import WiiScroll from "@/components/WiiScroll";



export default async function Page() {

  const [ranking, courses, players, events] = await Promise.all([
    getRanking(),
    getCourses(),
    getPlayers(),
    getEvents(50),
  ]);

  const playerNames = players.map((p: { name: string }) => p.name);
  const courseNames = courses.map((c: { course: string }) => c.course);

  // Mobile first: on a phone the panels are stacked and the page scrolls,
  // each panel with its own height. From lg they sit two by two and fill
  // the screen, with no page scroll.
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto lg:overflow-hidden">
      <div className="h-2"></div>
      <div className="flex shrink-0 flex-col gap-4 lg:h-1/2 lg:min-h-0 lg:shrink lg:flex-row">

        {/* The podium sizes its figures from its own height, so it needs a fixed one when stacked */}
        <div className="h-72 shrink-0 rounded-lg lg:h-auto lg:flex-1">
          <Podium entries={ranking.slice(0, 3)} />
        </div>

        <WiiScroll className="h-80 shrink-0 lg:h-auto lg:flex-1">
          <SkillTable entries={ranking} />
        </WiiScroll>
      </div>


      <div className="flex shrink-0 flex-col gap-4 lg:h-1/2 lg:min-h-0 lg:shrink lg:flex-row">

        <WiiScroll className="h-96 shrink-0 lg:h-auto lg:flex-3">
          <EventLog events={events} players={players} />
        </WiiScroll>

        <WiiScroll className="h-80 shrink-0 lg:h-auto lg:flex-2">
          <RecordPlayerRowCourseColumn players={players} courses={courseNames} />
        </WiiScroll>
      </div>

    </div>
  );
}
