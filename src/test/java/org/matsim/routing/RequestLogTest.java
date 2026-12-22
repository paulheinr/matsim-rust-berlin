package org.matsim.routing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.matsim.schemas.io.types.GenericRoute;
import org.matsim.schemas.io.types.Leg;
import org.matsim.schemas.io.types.PtRoute;
import org.matsim.schemas.io.types.PtRouteDescription;
import org.matsim.schemas.services.routing.v1.Request;
import org.matsim.schemas.services.routing.v1.Response;
import picocli.CommandLine;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;
import java.util.zip.GZIPInputStream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RequestLogTest {
    private static final long S = 1_000_000_000L;

    @TempDir
    Path output;

    @Test
    void ptLegsHasEveryPtLegOfARouteWithATransfer() throws IOException {
        Response response = Response.newBuilder()
                .addLegs(walk(100, 50))
                .addLegs(pt("lineA", "routeA", "stop1", "stop2", 150, 180, 300))
                .addLegs(walk(450, 60))
                .addLegs(pt("lineB", "routeB", "stop3", "stop4", 510, 600, 390))
                .addLegs(walk(900, 40))
                .build();

        assertEquals("lineA|routeA|stop1|stop2|150.000|180.000|450.000;lineB|routeB|stop3|stop4|510.000|600.000|900.000",
                record(response, "pt_legs"));
        // the older columns still describe the first pt leg
        assertEquals("lineA", record(response, "pt_line"));
        assertEquals("180.000", record(response, "pt_boarding"));
        assertEquals("940.000", record(response, "arrival"));
    }

    @Test
    void ptLegsIsEmptyWithoutPt() throws IOException {
        assertEquals("", record(Response.newBuilder().addLegs(walk(100, 50)).build(), "pt_legs"));
        assertEquals("", record(null, "pt_legs"));
    }

    @Test
    void ptLegsCanBeSwitchedOff() throws IOException {
        Response response = Response.newBuilder().addLegs(pt("lineA", "routeA", "stop1", "stop2", 150, 180, 300)).build();

        assertEquals("", record(response, "pt_legs", false));
        assertEquals("lineA", record(response, "pt_line", false));
    }

    @Test
    void theRouterWritesPtLegsByDefault() {
        assertTrue(ptLegsOption());
        assertTrue(ptLegsOption("--request-log-pt-legs"));
        assertFalse(ptLegsOption("--no-request-log-pt-legs"));
    }

    private static boolean ptLegsOption(String... args) {
        CommandLine router = new CommandLine(new RoutingServer());
        router.parseArgs(Stream.concat(Stream.of("--config", "config.xml"), Stream.of(args)).toArray(String[]::new));
        return router.getCommandSpec().findOption("--request-log-pt-legs").getValue();
    }

    private String record(Response response, String column) throws IOException {
        return record(response, column, true);
    }

    /**
     * Writes a log with one request and returns the value of {@code column}.
     */
    private String record(Response response, String column, boolean writePtLegs) throws IOException {
        Path file = this.output.resolve("requests.csv.gz");
        try (RequestLog log = RequestLog.open(file, writePtLegs)) {
            log.record(Request.getDefaultInstance(), null, response, 0, 0, 0, new RequestLog.Stamps(null, 0, null, null, 0));
        }
        List<String> lines;
        try (var reader = new BufferedReader(new InputStreamReader(new GZIPInputStream(Files.newInputStream(file))))) {
            lines = reader.lines().toList();
        }
        List<String> columns = List.of(lines.get(0).split(","));
        String[] fields = lines.get(1).split(",", -1);
        assertEquals(columns.size(), fields.length, lines.get(1));
        return fields[columns.indexOf(column)];
    }

    private static Leg walk(long departure, long travelTime) {
        return Leg.newBuilder().setMode("walk").setDepTimeNs(departure * S).setTravTimeNs(travelTime * S)
                .setGenericRoute(GenericRoute.getDefaultInstance()).build();
    }

    private static Leg pt(String line, String route, String access, String egress, long departure, long boarding, long travelTime) {
        return Leg.newBuilder().setMode("pt").setDepTimeNs(departure * S).setTravTimeNs(travelTime * S)
                .setPtRoute(PtRoute.newBuilder().setInformation(PtRouteDescription.newBuilder()
                        .setTransitLineId(line).setTransitRouteId(route).setBoardingTimeNs(boarding * S)
                        .setAccessFacilityId(access).setEgressFacilityId(egress)))
                .build();
    }
}
